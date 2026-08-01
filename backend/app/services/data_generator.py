from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class CampaignProfile:
    platform: str
    campaign_id: str
    campaign_name: str
    source_sku: str
    campaign_type: str
    audience_type: str
    daily_budget: float
    base_roas: float
    ctr: float
    cvr: float
    aov: float
    new_customer_share: float
    utilization: float
    frequency: float = 0.0
    lost_share: float = 0.0
    attribution_model: str = ""
    # Planted response-curve truth. Defaults preserve base ROAS at the
    # campaign's reference budget under revenue = vmax*s/(half_spend+s).
    vmax: float = 0.0
    half_spend: float = 0.0

    def __post_init__(self) -> None:
        if self.half_spend <= 0:
            object.__setattr__(self, "half_spend", 1.5 * self.daily_budget)
        if self.vmax <= 0:
            object.__setattr__(
                self,
                "vmax",
                self.base_roas * 2.5 * self.daily_budget,
            )


PROFILES = [
    CampaignProfile("Meta", "M100", "Meta Prospecting Broad", "TC-TEE-BLK-M", "Prospecting", "Prospecting", 1200, 3.55, 0.014, 0.032, 68, 0.82, 0.95, 3.2, 0.0, "7d click / 1d view"),
    CampaignProfile("Meta", "M101", "Meta Retargeting DPA", "TC-TEE-WHT-L", "Retargeting", "Retargeting", 800, 4.45, 0.022, 0.047, 72, 0.18, 0.99, 7.4, 0.0, "7d click / 1d view"),
    CampaignProfile("Meta", "M102", "Meta Lookalike Bundles", "TC-BUNDLE-3PK-M", "Prospecting", "Prospecting", 1000, 4.05, 0.017, 0.038, 104, 0.74, 0.92, 4.1, 0.0, "7d click / 1d view"),
    CampaignProfile("Meta", "M103", "Meta Women Essentials", "TC-W-TEE-BLK-S", "Prospecting", "Prospecting", 650, 3.15, 0.013, 0.029, 64, 0.78, 0.86, 3.7, 0.0, "7d click / 1d view"),
    CampaignProfile("Google", "G200", "Google PMax Core Tees", "TEE_BLACK_MEDIUM", "Performance Max", "Prospecting", 900, 5.05, 0.031, 0.049, 70, 0.69, 1.00, 0.0, 0.24, "Data-driven"),
    CampaignProfile("Google", "G201", "Google Search Brand", "TEE_WHITE_LARGE", "Search", "Retargeting", 350, 6.35, 0.092, 0.083, 74, 0.12, 0.82, 0.0, 0.04, "Data-driven"),
    CampaignProfile("Google", "G202", "Google Shopping Bundles", "BUNDLE_3PK_MED", "Shopping", "Prospecting", 750, 4.80, 0.028, 0.044, 108, 0.72, 0.98, 0.0, 0.19, "Data-driven"),
    CampaignProfile("Google", "G203", "Google Nonbrand Search", "WOMENS_BLACK_SMALL", "Search", "Prospecting", 700, 3.75, 0.044, 0.036, 66, 0.77, 0.96, 0.0, 0.16, "Last click"),
]

PROFILE_BY_ID = {profile.campaign_id: profile for profile in PROFILES}

SKU_MAP = {
    "TC-TEE-BLK-M": "TEE-BLACK-M",
    "TEE_BLACK_MEDIUM": "TEE-BLACK-M",
    "TC-TEE-WHT-L": "TEE-WHITE-L",
    "TEE_WHITE_LARGE": "TEE-WHITE-L",
    "TC-BUNDLE-3PK-M": "BUNDLE-3PK-M",
    "BUNDLE_3PK_MED": "BUNDLE-3PK-M",
    "TC-W-TEE-BLK-S": "WOMENS-TEE-BLACK-S",
    "WOMENS_BLACK_SMALL": "WOMENS-TEE-BLACK-S",
}

PLATFORM_BIAS = {"Meta": 1.13, "Google": 1.06}


def _budget_schedule(
    profile: CampaignProfile,
    days: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Create identifiable budget experiments in 12-day blocks.

    A nearly flat budget cannot identify a response curve. The synthetic buyer
    therefore changes configured budgets every week or two, with values clipped
    to a realistic 50%-180% of the campaign's reference budget.
    """
    block = 12
    block_count = days // block + 2
    # A time-balanced low/high sequence avoids confounding spend with the
    # slow trend while still looking like buyer-driven budget experiments.
    base = np.array([0.58, 1.55, 0.76, 1.30, 0.92, 1.08, 1.30, 0.76, 1.55, 0.58, 1.08, 0.92])
    pattern = np.resize(base, block_count)
    steps = np.clip(pattern * rng.normal(1.0, 0.04, block_count), 0.50, 1.80)
    return np.repeat(steps, block)[:days] * profile.daily_budget


def _daily_row(
    profile: CampaignProfile,
    dt: pd.Timestamp,
    rng: np.random.Generator,
    day_index: int,
    daily_budget: float,
) -> dict:
    weekday_factor = 1.06 if dt.dayofweek in (4, 5, 6) else 0.97
    trend = 1 + 0.0005 * day_index
    promo = 1.12 if day_index in range(70, 77) else 1.0
    utilization = np.clip(profile.utilization + rng.normal(0, 0.045), 0.55, 1.08)
    spend = daily_budget * utilization

    cpm = 12.5 if profile.platform == "Meta" else 18.0
    impressions = max(500, spend / cpm * 1000 * rng.normal(1, 0.05))
    clicks = max(1, impressions * profile.ctr * rng.normal(1, 0.08))
    conversions = max(0.2, clicks * profile.cvr * rng.normal(1, 0.10))

    # Michaelis-Menten saturation in ABSOLUTE spend. ROAS is
    # vmax/(half_spend+spend), so it falls monotonically as spend rises.
    revenue_curve = profile.vmax * spend / (profile.half_spend + spend)
    revenue = revenue_curve * weekday_factor * trend * promo * rng.normal(1, 0.045)

    implied_conversions = revenue / profile.aov
    conversions = 0.58 * conversions + 0.42 * implied_conversions
    new_customers = conversions * profile.new_customer_share * rng.normal(1, 0.05)

    platform_bias = PLATFORM_BIAS[profile.platform]
    platform_revenue = revenue * platform_bias * rng.normal(1, 0.045)
    attributed_revenue = revenue * rng.normal(1, 0.025)

    return {
        "date": dt,
        "campaign_id": profile.campaign_id,
        "campaign_name": profile.campaign_name,
        "source_sku": profile.source_sku,
        "campaign_type": profile.campaign_type,
        "audience_type": profile.audience_type,
        "budget": round(daily_budget, 2),
        "spend": round(spend, 2),
        "impressions": int(round(impressions)),
        "clicks": int(round(clicks)),
        "conversions": round(conversions, 2),
        "new_customers": round(max(new_customers, 0), 2),
        "platform_revenue": round(max(platform_revenue, 0), 2),
        "shopify_revenue": round(max(attributed_revenue, 0), 2),
        "frequency": round(max(profile.frequency + rng.normal(0, 0.25), 0), 2)
        if profile.platform == "Meta"
        else 0.0,
        "lost_impression_share_budget": round(
            max(profile.lost_share + rng.normal(0, 0.025), 0), 3
        )
        if profile.platform == "Google"
        else 0.0,
        "attribution_model": profile.attribution_model,
    }


def _build_shopify_daily(df: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Create a store-level source of truth with paid de-duplication and organic sales.

    Campaign-level attributed revenue can overlap across channels. Store paid
    revenue removes that overlap. Organic revenue is generated independently of
    daily ad spend and averages roughly 20% of store revenue.
    """
    daily = (
        df.groupby("date", as_index=False)
        .agg(
            campaign_attributed_revenue=("shopify_revenue", "sum"),
            platform_reported_revenue=("platform_revenue", "sum"),
        )
        .sort_values("date")
        .reset_index(drop=True)
    )

    # Cross-channel de-duplication makes the store ledger lower than the sum of
    # campaign credits. This is a transparent planted assumption in synthetic data.
    daily["paid_revenue"] = (
        daily["campaign_attributed_revenue"]
        * 0.68
        * rng.normal(1.0, 0.012, len(daily))
    )

    base_paid = float(daily["paid_revenue"].median())
    organic_base = base_paid * 0.25  # approximately 20% of total revenue
    dates = pd.to_datetime(daily["date"])
    day_index = np.arange(len(daily))
    weekday = np.where(dates.dt.dayofweek.isin([4, 5, 6]), 1.05, 0.98)
    organic_trend = 1 + 0.0006 * day_index
    organic_promo = np.where((day_index >= 70) & (day_index < 77), 1.10, 1.0)
    daily["organic_revenue"] = (
        organic_base
        * weekday
        * organic_trend
        * organic_promo
        * rng.normal(1.0, 0.06, len(daily))
    )
    daily["total_revenue"] = daily["paid_revenue"] + daily["organic_revenue"]

    for column in [
        "campaign_attributed_revenue",
        "platform_reported_revenue",
        "paid_revenue",
        "organic_revenue",
        "total_revenue",
    ]:
        daily[column] = daily[column].clip(lower=0).round(2)
    daily["date"] = dates.dt.strftime("%Y-%m-%d")
    return daily


def generate_sample_data(
    output_dir: Path,
    days: int = 120,
    seed: int = 42,
) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    
    anchor_date = pd.Timestamp("2026-07-30")
    start = anchor_date - pd.to_timedelta(int(days), unit="D")
    dates = pd.date_range(
        start=start,
        periods=int(days),
        freq="D",
    )

    rows: list[dict] = []
    for profile in PROFILES:
        budget_schedule = _budget_schedule(profile, days, rng)
        for idx, (dt, daily_budget) in enumerate(zip(dates, budget_schedule)):
            # Intentional date gaps for the data-quality demonstration.
            if profile.campaign_id == "M103" and idx in (12, 13, 57):
                continue
            if profile.campaign_id == "G203" and idx in (28, 83):
                continue
            row = _daily_row(profile, dt, rng, idx, float(daily_budget))
            row["platform"] = profile.platform
            rows.append(row)

    df = pd.DataFrame(rows)
    store_source_df = df.copy()

    # Intentional missing fields that the ingestion layer must impute.
    for campaign_id, offset, column in [
        ("M100", 17, "clicks"),
        ("M102", 44, "shopify_revenue"),
        ("G200", 31, "conversions"),
        ("G203", 66, "new_customers"),
    ]:
        idxs = df.index[df["campaign_id"] == campaign_id]
        if len(idxs) > offset:
            df.loc[idxs[offset], column] = np.nan

    meta = df[df.platform == "Meta"].copy()
    google = df[df.platform == "Google"].copy()

    meta_export = meta.rename(
        columns={
            "source_sku": "product_code",
            "budget": "daily_budget",
            "conversions": "purchases",
            "platform_revenue": "platform_reported_revenue",
        }
    )[
        [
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
        ]
    ]
    meta_export["date"] = pd.to_datetime(meta_export["date"]).dt.strftime("%Y-%m-%d")

    google_export = google.rename(
        columns={
            "date": "report_date",
            "campaign_name": "campaign",
            "source_sku": "product_sku",
            "audience_type": "customer_segment",
            "budget": "daily_budget_amount",
            "spend": "cost",
            "new_customers": "new_customer_conversions",
            "platform_revenue": "conversion_value",
            "shopify_revenue": "ga4_revenue",
            "lost_impression_share_budget": "search_lost_is_budget",
        }
    )[
        [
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
        ]
    ]
    google_export["report_date"] = pd.to_datetime(
        google_export["report_date"]
    ).dt.strftime("%m/%d/%Y")

    # Intentional exact duplicates.
    meta_export = pd.concat(
        [meta_export, meta_export.iloc[[15, 90]]], ignore_index=True
    )
    google_export = pd.concat(
        [google_export, google_export.iloc[[22]]], ignore_index=True
    )

    sku_mapping = pd.DataFrame(
        [
            {
                "source_platform": "Meta" if source.startswith("TC-") else "Google",
                "source_sku": source,
                "canonical_sku": canonical,
            }
            for source, canonical in SKU_MAP.items()
        ]
    )

    inventory = pd.DataFrame(
        [
            {
                "canonical_sku": "TEE-BLACK-M",
                "product_name": "Classic Crew Tee - Black / M",
                "units_available": 1820,
                "days_of_inventory": 24.0,
                "stockout_risk": "LOW",
            },
            {
                "canonical_sku": "TEE-WHITE-L",
                "product_name": "Classic Crew Tee - White / L",
                "units_available": 760,
                "days_of_inventory": 11.0,
                "stockout_risk": "MEDIUM",
            },
            {
                "canonical_sku": "BUNDLE-3PK-M",
                "product_name": "Three Pack Crew Tees / M",
                "units_available": 2450,
                "days_of_inventory": 31.0,
                "stockout_risk": "LOW",
            },
            {
                "canonical_sku": "WOMENS-TEE-BLACK-S",
                "product_name": "Women's Classic Tee - Black / S",
                "units_available": 210,
                "days_of_inventory": 5.0,
                "stockout_risk": "HIGH",
            },
        ]
    )

    shopify_daily = _build_shopify_daily(store_source_df, rng)
    truth = pd.DataFrame(
        [
            {
                "campaign_id": profile.campaign_id,
                "platform": profile.platform,
                "reference_budget": profile.daily_budget,
                "base_roas_at_reference_budget": profile.base_roas,
                "planted_vmax": profile.vmax,
                "planted_half_spend": profile.half_spend,
                "planted_platform_bias": PLATFORM_BIAS[profile.platform],
            }
            for profile in PROFILES
        ]
    )

    paths = {
        "meta": output_dir / "meta_ads_sample.csv",
        "google": output_dir / "google_ads_sample.csv",
        "sku_mapping": output_dir / "sku_mapping.csv",
        "inventory": output_dir / "inventory.csv",
        "shopify_daily": output_dir / "shopify_daily.csv",
        "synthetic_truth": output_dir / "synthetic_truth.csv",
    }
    meta_export.to_csv(paths["meta"], index=False)
    google_export.to_csv(paths["google"], index=False)
    sku_mapping.to_csv(paths["sku_mapping"], index=False)
    inventory.to_csv(paths["inventory"], index=False)
    shopify_daily.to_csv(paths["shopify_daily"], index=False)
    truth.to_csv(paths["synthetic_truth"], index=False)
    return paths
