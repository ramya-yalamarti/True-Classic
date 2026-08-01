from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import BinaryIO

import numpy as np
import pandas as pd
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..models import CampaignPerformance, DataIssue, Inventory, ShopifyDaily


NUMERIC_COLUMNS = [
    "budget",
    "spend",
    "impressions",
    "clicks",
    "conversions",
    "new_customers",
    "platform_revenue",
    "attributed_revenue",
    "frequency",
    "lost_impression_share_budget",
]


@dataclass
class IngestionResult:
    rows_loaded: int
    duplicates_removed: int
    missing_values_imputed: int
    unmatched_skus: int
    attribution_conflicts: int
    date_gaps: int
    store_days_loaded: int
    quality_score: float

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def _read_csv(source: Path | bytes | BinaryIO) -> pd.DataFrame:
    if isinstance(source, Path):
        return pd.read_csv(source)
    if isinstance(source, bytes):
        return pd.read_csv(BytesIO(source))
    return pd.read_csv(source)


def _normalize_meta(df: pd.DataFrame) -> pd.DataFrame:
    expected = {
        "date",
        "campaign_id",
        "campaign_name",
        "campaign_type",
        "audience_type",
        "product_code",
        "daily_budget",
        "spend",
        "impressions",
        "clicks",
        "purchases",
        "new_customers",
        "platform_reported_revenue",
        "shopify_revenue",
        "frequency",
        "attribution_model",
    }
    missing = expected - set(df.columns)
    if missing:
        raise ValueError(f"Meta export is missing columns: {sorted(missing)}")

    out = df.rename(
        columns={
            "product_code": "source_sku",
            "daily_budget": "budget",
            "purchases": "conversions",
            "platform_reported_revenue": "platform_revenue",
            "shopify_revenue": "attributed_revenue",
        }
    ).copy()
    out["platform"] = "Meta"
    out["lost_impression_share_budget"] = 0.0
    return out


def _normalize_google(df: pd.DataFrame) -> pd.DataFrame:
    expected = {
        "report_date",
        "campaign_id",
        "campaign",
        "campaign_type",
        "customer_segment",
        "product_sku",
        "daily_budget_amount",
        "cost",
        "impressions",
        "clicks",
        "conversions",
        "new_customer_conversions",
        "conversion_value",
        "ga4_revenue",
        "search_lost_is_budget",
        "attribution_model",
    }
    missing = expected - set(df.columns)
    if missing:
        raise ValueError(f"Google export is missing columns: {sorted(missing)}")

    out = df.rename(
        columns={
            "report_date": "date",
            "campaign": "campaign_name",
            "customer_segment": "audience_type",
            "product_sku": "source_sku",
            "daily_budget_amount": "budget",
            "cost": "spend",
            "new_customer_conversions": "new_customers",
            "conversion_value": "platform_revenue",
            "ga4_revenue": "attributed_revenue",
            "search_lost_is_budget": "lost_impression_share_budget",
        }
    ).copy()
    out["platform"] = "Google"
    out["frequency"] = 0.0
    return out


def _load_mapping(mapping_source: Path | bytes | BinaryIO) -> dict[tuple[str, str], str]:
    mapping = _read_csv(mapping_source)
    required = {"source_platform", "source_sku", "canonical_sku"}
    if required - set(mapping.columns):
        raise ValueError(
            "SKU mapping must contain source_platform, source_sku, canonical_sku"
        )
    return {
        (str(row.source_platform).strip(), str(row.source_sku).strip()): str(
            row.canonical_sku
        ).strip()
        for row in mapping.itertuples(index=False)
    }


def _load_inventory(
    session: Session,
    inventory_source: Path | bytes | BinaryIO,
) -> None:
    inventory = _read_csv(inventory_source)
    required = {
        "canonical_sku",
        "product_name",
        "units_available",
        "days_of_inventory",
        "stockout_risk",
    }
    if required - set(inventory.columns):
        raise ValueError("Inventory file has an invalid schema")
    session.execute(delete(Inventory))
    for row in inventory.itertuples(index=False):
        session.add(
            Inventory(
                canonical_sku=str(row.canonical_sku),
                product_name=str(row.product_name),
                units_available=int(row.units_available),
                days_of_inventory=float(row.days_of_inventory),
                stockout_risk=str(row.stockout_risk).upper(),
            )
        )


def _load_shopify_daily(
    session: Session,
    shopify_source: Path | bytes | BinaryIO | None,
    combined: pd.DataFrame,
) -> tuple[int, bool]:
    """Load the store ledger, or create a conservative derived fallback."""
    session.execute(delete(ShopifyDaily))
    derived = shopify_source is None
    if shopify_source is not None:
        store = _read_csv(shopify_source)
        required = {
            "date",
            "campaign_attributed_revenue",
            "platform_reported_revenue",
            "paid_revenue",
            "organic_revenue",
            "total_revenue",
        }
        missing = required - set(store.columns)
        if missing:
            raise ValueError(
                f"Shopify daily export is missing columns: {sorted(missing)}"
            )
    else:
        store = (
            combined.groupby("date", as_index=False)
            .agg(
                campaign_attributed_revenue=("attributed_revenue", "sum"),
                platform_reported_revenue=("platform_revenue", "sum"),
            )
            .copy()
        )
        store["paid_revenue"] = store["campaign_attributed_revenue"]
        store["organic_revenue"] = 0.0
        store["total_revenue"] = store["paid_revenue"]

    store["date"] = pd.to_datetime(store["date"], errors="coerce", format="mixed")
    store = store.dropna(subset=["date"]).drop_duplicates(subset=["date"], keep="last")
    numeric = [
        "campaign_attributed_revenue",
        "platform_reported_revenue",
        "paid_revenue",
        "organic_revenue",
        "total_revenue",
    ]
    for column in numeric:
        store[column] = pd.to_numeric(store[column], errors="coerce").fillna(0.0)
        store[column] = store[column].clip(lower=0.0)

    for row in store.itertuples(index=False):
        session.add(
            ShopifyDaily(
                date=row.date.date(),
                campaign_attributed_revenue=float(row.campaign_attributed_revenue),
                platform_reported_revenue=float(row.platform_reported_revenue),
                paid_revenue=float(row.paid_revenue),
                organic_revenue=float(row.organic_revenue),
                total_revenue=float(row.total_revenue),
            )
        )
    return len(store), derived


def ingest(
    session: Session,
    meta_source: Path | bytes | BinaryIO,
    google_source: Path | bytes | BinaryIO,
    mapping_source: Path | bytes | BinaryIO,
    inventory_source: Path | bytes | BinaryIO,
    shopify_source: Path | bytes | BinaryIO | None = None,
) -> IngestionResult:
    meta_raw = _read_csv(meta_source)
    google_raw = _read_csv(google_source)
    raw_count = len(meta_raw) + len(google_raw)
    duplicate_count = int(
        meta_raw.duplicated().sum() + google_raw.duplicated().sum()
    )
    meta_raw = meta_raw.drop_duplicates().copy()
    google_raw = google_raw.drop_duplicates().copy()

    meta = _normalize_meta(meta_raw)
    google = _normalize_google(google_raw)
    combined = pd.concat([meta, google], ignore_index=True, sort=False)

    combined["date"] = pd.to_datetime(
        combined["date"], errors="coerce", format="mixed"
    )
    invalid_dates = int(combined["date"].isna().sum())
    combined = combined.dropna(
        subset=["date", "campaign_id", "campaign_name"]
    ).copy()

    missing_before = int(combined[NUMERIC_COLUMNS].isna().sum().sum())
    for column in NUMERIC_COLUMNS:
        combined[column] = pd.to_numeric(combined[column], errors="coerce")
        medians = combined.groupby("campaign_id")[column].transform("median")
        combined[column] = combined[column].fillna(medians).fillna(0.0)

    sku_map = _load_mapping(mapping_source)
    combined["canonical_sku"] = [
        sku_map.get((platform, str(source_sku).strip()), "UNMATCHED")
        for platform, source_sku in zip(
            combined["platform"], combined["source_sku"]
        )
    ]

    attributed = combined["attributed_revenue"].replace(0, np.nan)
    attribution_delta = (
        combined["platform_revenue"] - combined["attributed_revenue"]
    ).abs() / attributed
    conflict_mask = attribution_delta.fillna(0) > 0.15
    unmatched_mask = combined["canonical_sku"] == "UNMATCHED"

    status = np.where(unmatched_mask, "UNMATCHED_SKU", "OK")
    status = np.where(
        conflict_mask,
        np.where(
            status == "OK",
            "ATTRIBUTION_CONFLICT",
            status + "|ATTRIBUTION_CONFLICT",
        ),
        status,
    )
    combined["data_quality_status"] = status

    date_gap_count = 0
    gap_records: list[tuple[str, str, str]] = []
    for (platform, campaign_id), group in combined.groupby(
        ["platform", "campaign_id"]
    ):
        dates = pd.DatetimeIndex(group["date"].dropna().dt.normalize().unique())
        if len(dates) < 2:
            continue
        expected = pd.date_range(dates.min(), dates.max(), freq="D")
        missing_dates = expected.difference(dates)
        date_gap_count += len(missing_dates)
        for dt in missing_dates[:10]:
            gap_records.append((platform, campaign_id, dt.strftime("%Y-%m-%d")))

    session.execute(delete(CampaignPerformance))
    session.execute(delete(DataIssue))
    _load_inventory(session, inventory_source)
    store_days, derived_store = _load_shopify_daily(
        session, shopify_source, combined
    )

    if duplicate_count:
        session.add(
            DataIssue(
                issue_type="DUPLICATE",
                severity="MEDIUM",
                message=f"Removed {duplicate_count} exact duplicate records.",
            )
        )
    if missing_before:
        session.add(
            DataIssue(
                issue_type="MISSING_VALUE",
                severity="MEDIUM",
                message=(
                    f"Imputed {missing_before} missing numeric values using "
                    "campaign medians."
                ),
            )
        )
    if invalid_dates:
        session.add(
            DataIssue(
                issue_type="INVALID_DATE",
                severity="HIGH",
                message=f"Dropped {invalid_dates} records with invalid dates.",
            )
        )
    if derived_store:
        session.add(
            DataIssue(
                issue_type="STORE_LEDGER_DERIVED",
                severity="MEDIUM",
                message=(
                    "No Shopify daily ledger was supplied. Store revenue was "
                    "derived from campaign attribution, so true blended ROAS "
                    "cannot include organic revenue or cross-channel de-duplication."
                ),
            )
        )

    for row in combined.itertuples(index=False):
        session.add(
            CampaignPerformance(
                date=row.date.date(),
                platform=str(row.platform),
                campaign_id=str(row.campaign_id),
                campaign_name=str(row.campaign_name),
                campaign_type=str(row.campaign_type),
                audience_type=str(row.audience_type),
                source_sku=str(row.source_sku),
                canonical_sku=str(row.canonical_sku),
                budget=float(row.budget),
                spend=float(row.spend),
                impressions=float(row.impressions),
                clicks=float(row.clicks),
                conversions=float(row.conversions),
                new_customers=float(row.new_customers),
                platform_revenue=float(row.platform_revenue),
                attributed_revenue=float(row.attributed_revenue),
                frequency=float(row.frequency),
                lost_impression_share_budget=float(
                    row.lost_impression_share_budget
                ),
                attribution_model=str(row.attribution_model),
                data_quality_status=str(row.data_quality_status),
            )
        )

    for row in combined[unmatched_mask].head(25).itertuples(index=False):
        session.add(
            DataIssue(
                issue_type="UNMATCHED_SKU",
                severity="HIGH",
                platform=row.platform,
                campaign_id=row.campaign_id,
                row_reference=f"{row.date.date()} / {row.source_sku}",
                message=(
                    f"No canonical mapping found for source SKU {row.source_sku}."
                ),
            )
        )

    for row in combined[conflict_mask].head(25).itertuples(index=False):
        session.add(
            DataIssue(
                issue_type="ATTRIBUTION_CONFLICT",
                severity="MEDIUM",
                platform=row.platform,
                campaign_id=row.campaign_id,
                row_reference=f"{row.date.date()} / {row.source_sku}",
                message=(
                    f"Platform revenue ${row.platform_revenue:,.0f} differs from "
                    f"Shopify/GA4 revenue ${row.attributed_revenue:,.0f} by more "
                    "than 15%."
                ),
            )
        )

    for platform, campaign_id, missing_date in gap_records:
        session.add(
            DataIssue(
                issue_type="DATE_GAP",
                severity="LOW",
                platform=platform,
                campaign_id=campaign_id,
                row_reference=missing_date,
                message=f"No performance record was received for {missing_date}.",
            )
        )

    penalties = (
        duplicate_count
        + missing_before
        + invalid_dates * 3
        + unmatched_mask.sum() * 2
        + conflict_mask.sum() * 0.5
        + date_gap_count
    )
    quality_score = max(
        0.0,
        min(100.0, 100.0 - (penalties / max(raw_count, 1) * 100.0)),
    )

    return IngestionResult(
        rows_loaded=len(combined),
        duplicates_removed=duplicate_count,
        missing_values_imputed=missing_before,
        unmatched_skus=int(unmatched_mask.sum()),
        attribution_conflicts=int(conflict_mask.sum()),
        date_gaps=int(date_gap_count),
        store_days_loaded=int(store_days),
        quality_score=round(quality_score, 1),
    )


def get_issue_summary(session: Session) -> dict:
    issues = session.scalars(
        select(DataIssue).order_by(
            DataIssue.severity.desc(), DataIssue.id.desc()
        )
    ).all()
    counts: dict[str, int] = {}
    rows = []
    for issue in issues:
        counts[issue.issue_type] = counts.get(issue.issue_type, 0) + 1
        rows.append(
            {
                "id": issue.id,
                "type": issue.issue_type,
                "severity": issue.severity,
                "platform": issue.platform,
                "campaign_id": issue.campaign_id,
                "row_reference": issue.row_reference,
                "message": issue.message,
            }
        )
    return {"counts": counts, "issues": rows}
