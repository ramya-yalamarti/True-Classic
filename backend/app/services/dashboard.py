from __future__ import annotations

from collections import defaultdict
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import DEFAULT_TARGET_ROAS
from ..models import CampaignPerformance, DataIssue, Inventory, Recommendation, ShopifyDaily

# Utilization thresholds for the "eliminate waste and underspend" success criterion.
CAPPED_DAY_UTILIZATION = 0.98
UNDERSPEND_DAY_UTILIZATION = 0.85
CAPPED_DAY_SHARE = 0.30


def _safe_div(a: float, b: float) -> float:
    return a / b if b else 0.0


def _utilization_flag(utilization: float, capped_share: float, roas: float) -> dict[str, str]:
    """Classify a campaign on the two-sided budget-waste risk.

    Efficient campaigns that keep hitting their cap are leaving revenue on the
    table; campaigns that burn a full budget below target are wasting cash; and
    campaigns that never deliver their budget are a separate delivery problem.
    """
    if utilization <= UNDERSPEND_DAY_UTILIZATION:
        return {
            "flag": "UNDERSPENDING",
            "severity": "warn",
            "action": "Budget is not being delivered. Reallocate it or fix targeting and bids.",
        }
    if utilization >= 0.95 and roas < DEFAULT_TARGET_ROAS:
        return {
            "flag": "WASTING_SPEND",
            "severity": "bad",
            "action": f"Full budget delivered below the {DEFAULT_TARGET_ROAS:.1f}x target. Reduce budget.",
        }
    if capped_share >= CAPPED_DAY_SHARE and roas >= DEFAULT_TARGET_ROAS:
        return {
            "flag": "CAPPED_EFFICIENT",
            "severity": "good",
            "action": "Efficient campaign hits its daily cap. Increase budget to capture lost revenue.",
        }
    return {"flag": "HEALTHY", "severity": "neutral", "action": "Delivery and efficiency are both within range."}


def summary(session: Session) -> dict[str, Any]:
    rows = session.scalars(select(CampaignPerformance)).all()
    if not rows:
        return {
            "loaded": False,
            "kpis": {},
            "platforms": [],
            "campaigns": [],
            "inventory": [],
            "issue_count": 0,
            "recommendation_count": 0,
        }

    total_spend = sum(r.spend for r in rows)
    total_attributed_revenue = sum(r.attributed_revenue for r in rows)
    total_platform_revenue = sum(r.platform_revenue for r in rows)
    total_new_customers = sum(r.new_customers for r in rows)
    total_budget = sum(r.budget for r in rows)

    store_rows = session.scalars(select(ShopifyDaily).order_by(ShopifyDaily.date)).all()
    store_paid_revenue = sum(r.paid_revenue for r in store_rows)
    store_organic_revenue = sum(r.organic_revenue for r in store_rows)
    store_total_revenue = sum(r.total_revenue for r in store_rows)
    if not store_rows:
        store_paid_revenue = total_attributed_revenue
        store_total_revenue = total_attributed_revenue

    by_platform: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    by_campaign: dict[str, dict[str, Any]] = {}
    for r in rows:
        p = by_platform[r.platform]
        p["spend"] += r.spend
        p["revenue"] += r.attributed_revenue
        p["platform_revenue"] += r.platform_revenue
        p["new_customers"] += r.new_customers
        p["budget"] += r.budget

        c = by_campaign.setdefault(
            r.campaign_id,
            {
                "campaign_id": r.campaign_id,
                "campaign_name": r.campaign_name,
                "platform": r.platform,
                "audience_type": r.audience_type,
                "canonical_sku": r.canonical_sku,
                "spend": 0.0,
                "revenue": 0.0,
                "platform_revenue": 0.0,
                "new_customers": 0.0,
                "budget": 0.0,
                "days": 0,
                "capped_days": 0,
                "underspend_days": 0,
            },
        )
        c["spend"] += r.spend
        c["revenue"] += r.attributed_revenue
        c["platform_revenue"] += r.platform_revenue
        c["new_customers"] += r.new_customers
        c["budget"] += r.budget
        c["days"] += 1

        day_utilization = _safe_div(r.spend, r.budget)
        if day_utilization >= CAPPED_DAY_UTILIZATION:
            c["capped_days"] += 1
        elif day_utilization <= UNDERSPEND_DAY_UTILIZATION:
            c["underspend_days"] += 1

    platform_rows = []
    for platform, p in by_platform.items():
        platform_rows.append(
            {
                "platform": platform,
                "spend": round(p["spend"], 2),
                "revenue": round(p["revenue"], 2),
                "platform_revenue": round(p["platform_revenue"], 2),
                "roas": round(_safe_div(p["revenue"], p["spend"]), 2),
                "reported_roas": round(_safe_div(p["platform_revenue"], p["spend"]), 2),
                "overclaim_ratio": round(_safe_div(p["platform_revenue"], p["revenue"]), 3),
                "nc_cpa": round(_safe_div(p["spend"], p["new_customers"]), 2),
                "utilization": round(_safe_div(p["spend"], p["budget"]), 3),
            }
        )

    campaign_rows = []
    wasted_spend = 0.0
    unspent_budget = 0.0
    for c in by_campaign.values():
        utilization = _safe_div(c["spend"], c["budget"])
        capped_share = _safe_div(c["capped_days"], c["days"])
        roas = _safe_div(c["revenue"], c["spend"])
        verdict = _utilization_flag(utilization, capped_share, roas)

        if verdict["flag"] == "WASTING_SPEND":
            wasted_spend += c["spend"]
        if verdict["flag"] == "UNDERSPENDING":
            unspent_budget += max(c["budget"] - c["spend"], 0.0)

        campaign_rows.append(
            {
                **{
                    k: c[k]
                    for k in [
                        "campaign_id",
                        "campaign_name",
                        "platform",
                        "audience_type",
                        "canonical_sku",
                    ]
                },
                "avg_daily_spend": round(_safe_div(c["spend"], c["days"]), 2),
                "avg_daily_budget": round(_safe_div(c["budget"], c["days"]), 2),
                "roas": round(roas, 2),
                "reported_roas": round(_safe_div(c["platform_revenue"], c["spend"]), 2),
                "nc_cpa": round(_safe_div(c["spend"], c["new_customers"]), 2),
                "utilization": round(utilization, 3),
                "capped_days": c["capped_days"],
                "underspend_days": c["underspend_days"],
                "capped_day_share": round(capped_share, 3),
                "utilization_flag": verdict["flag"],
                "utilization_severity": verdict["severity"],
                "utilization_action": verdict["action"],
            }
        )
    campaign_rows.sort(key=lambda x: x["roas"], reverse=True)

    flag_counts = {
        flag: sum(1 for c in campaign_rows if c["utilization_flag"] == flag)
        for flag in ("CAPPED_EFFICIENT", "WASTING_SPEND", "UNDERSPENDING", "HEALTHY")
    }

    inventory = session.scalars(select(Inventory).order_by(Inventory.days_of_inventory)).all()
    issue_count = session.scalar(select(func.count()).select_from(DataIssue)) or 0
    recommendation_count = session.scalar(select(func.count()).select_from(Recommendation)) or 0

    return {
        "loaded": True,
        "kpis": {
            "spend": round(total_spend, 2),
            "revenue": round(total_attributed_revenue, 2),
            "attributed_revenue": round(total_attributed_revenue, 2),
            "platform_reported_revenue": round(total_platform_revenue, 2),
            "store_paid_revenue": round(store_paid_revenue, 2),
            "organic_revenue": round(store_organic_revenue, 2),
            "store_total_revenue": round(store_total_revenue, 2),
            "blended_roas": round(_safe_div(store_total_revenue, total_spend), 2),
            "attributed_roas": round(_safe_div(total_attributed_revenue, total_spend), 2),
            "platform_reported_roas": round(_safe_div(total_platform_revenue, total_spend), 2),
            "attribution_gap": round(total_platform_revenue - store_total_revenue, 2),
            "organic_share": round(_safe_div(store_organic_revenue, store_total_revenue), 3),
            "nc_cpa": round(_safe_div(total_spend, total_new_customers), 2),
            "budget_utilization": round(_safe_div(total_spend, total_budget), 3),
            "target_roas": DEFAULT_TARGET_ROAS,
            "capped_campaigns": flag_counts["CAPPED_EFFICIENT"],
            "wasting_campaigns": flag_counts["WASTING_SPEND"],
            "underspending_campaigns": flag_counts["UNDERSPENDING"],
            "wasted_spend": round(wasted_spend, 2),
            "unspent_budget": round(unspent_budget, 2),
            "records": len(rows),
            "campaigns": len(by_campaign),
            "store_days": len(store_rows),
        },
        "platforms": sorted(platform_rows, key=lambda x: x["platform"]),
        "campaigns": campaign_rows,
        "inventory": [
            {
                "canonical_sku": i.canonical_sku,
                "product_name": i.product_name,
                "units_available": i.units_available,
                "days_of_inventory": i.days_of_inventory,
                "stockout_risk": i.stockout_risk,
            }
            for i in inventory
        ],
        "issue_count": issue_count,
        "recommendation_count": recommendation_count,
    }
