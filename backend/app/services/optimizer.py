from __future__ import annotations

from datetime import UTC, datetime
import json
import math
import uuid
from typing import Any

import numpy as np
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..models import ExecutionLog, Recommendation
from ..schemas import OptimizerRequest
from .forecasting import response_curves, store_economics


def _interp(
    points: list[dict[str, Any]],
    budget: float,
    field: str = "revenue",
) -> float:
    """Interpolate a fitted response field on configured daily budget."""
    xs = np.array([p["budget"] for p in points], dtype=float)
    ys = np.array(
        [p[field] if p.get(field) is not None else np.nan for p in points],
        dtype=float,
    )
    mask = ~np.isnan(ys)
    xs, ys = xs[mask], ys[mask]
    if len(xs) == 0:
        return 0.0
    if len(xs) == 1:
        return float(ys[0])
    return float(np.interp(budget, xs, ys, left=ys[0], right=ys[-1]))


def _marginal_metrics(
    curve: dict[str, Any],
    from_budget: float,
    to_budget: float,
) -> tuple[float, float]:
    """Return marginal ROAS and incremental revenue per budget dollar."""
    from_revenue = _interp(curve["points"], from_budget, "revenue")
    to_revenue = _interp(curve["points"], to_budget, "revenue")
    from_spend = _interp(curve["points"], from_budget, "expected_spend")
    to_spend = _interp(curve["points"], to_budget, "expected_spend")

    revenue_change = to_revenue - from_revenue
    spend_change = to_spend - from_spend
    budget_change = to_budget - from_budget

    marginal_roas = revenue_change / max(abs(spend_change), 1.0)
    revenue_per_budget_dollar = revenue_change / max(abs(budget_change), 1.0)
    return float(marginal_roas), float(revenue_per_budget_dollar)


def _allocate_budget(
    states: dict[str, dict[str, Any]],
    total_budget: float,
    increment: float,
) -> float:
    """Allocate a fixed envelope across separable concave response curves.

    For discrete increments, repeatedly choosing the largest available marginal
    revenue is optimal when each campaign response is concave. A brute-force test
    in the suite verifies this property on a three-campaign grid.
    """
    allocated = sum(float(state["budget"]) for state in states.values())
    remaining = max(0.0, total_budget - allocated)

    while remaining >= increment - 1e-6:
        candidates: list[tuple[float, str]] = []
        for campaign_id, state in states.items():
            next_budget = state["budget"] + increment
            if next_budget > state["max"] + 1e-6:
                continue
            _, revenue_per_budget = _marginal_metrics(
                state["curve"], state["budget"], next_budget
            )
            candidates.append((revenue_per_budget, campaign_id))
        if not candidates:
            break
        candidates.sort(reverse=True)
        states[candidates[0][1]]["budget"] += increment
        remaining -= increment

    # Assign only the non-increment remainder, still respecting caps.
    if remaining > 0.01:
        capacity = [
            state
            for state in states.values()
            if state["budget"] + remaining <= state["max"] + 1e-6
        ]
        if capacity:
            best = max(
                capacity,
                key=lambda state: _interp(
                    state["curve"]["points"],
                    state["budget"] + remaining,
                    "revenue",
                )
                - _interp(
                    state["curve"]["points"], state["budget"], "revenue"
                ),
            )
            best["budget"] += remaining
            remaining = 0.0
    return float(remaining)


def _explanation(
    curve: dict[str, Any],
    current_budget: float,
    proposed_budget: float,
    projected_roas: float,
    marginal_roas: float,
    revenue_change: float,
    current_spend: float,
    proposed_spend: float,
    extrapolation_blocked: bool = False,
) -> str:
    direction = "increase" if proposed_budget > current_budget else "reduce"
    if curve["stockout_risk"] == "HIGH":
        base = (
            f"Reduce the configured daily budget because {curve['canonical_sku']} "
            f"has high stockout risk and only {curve.get('days_of_inventory', 'limited')} "
            "days of inventory."
        )
    else:
        signal = "measured diminishing returns"
        if (
            curve["platform"] == "Google"
            and proposed_budget > current_budget
            and curve["current_utilization"] >= 0.95
        ):
            signal = "budget-constrained demand with declining marginal return"
        impact = (
            f"increase paid-attributed daily revenue by ${abs(revenue_change):,.0f}"
            if revenue_change >= 0
            else f"decrease paid-attributed daily revenue by ${abs(revenue_change):,.0f}"
        )
        base = (
            f"{direction.capitalize()} the configured daily budget from "
            f"${current_budget:,.0f} to ${proposed_budget:,.0f}. Expected daily "
            f"spend changes from ${current_spend:,.0f} to ${proposed_spend:,.0f}. "
            f"The fitted response curve indicates {signal}; marginal ROAS is "
            f"{marginal_roas:.2f}x and projected campaign ROAS is "
            f"{projected_roas:.2f}x. This is expected to {impact}."
        )

    evidence = (
        f" Curve evidence: {curve.get('observations', 0)} observations, spend CV "
        f"{float(curve.get('spend_cv', 0)) * 100:.1f}%, fit R² "
        f"{float(curve.get('fit_r2') or 0):.2f}, observed spend range "
        f"${float(curve.get('spend_observed_min', 0)):,.0f}–"
        f"${float(curve.get('spend_observed_max', 0)):,.0f}."
    )
    if extrapolation_blocked:
        # The bound fires at either end of the observed range (see the raw_min / raw_max
        # clamps in _allocate), so this states the guarantee rather than naming a side.
        evidence += (
            " The allocation was clamped to stay inside the historically tested spend "
            "range, so the recommendation does not extrapolate beyond measured behaviour."
        )
    return base + evidence


def _enforce_prospecting_share(
    states: dict[str, dict[str, Any]],
    minimum_share: float,
    increment: float,
) -> None:
    def share() -> float:
        prospecting = sum(
            state["budget"]
            for state in states.values()
            if state["curve"]["audience_type"] == "Prospecting"
        )
        total = sum(state["budget"] for state in states.values())
        return prospecting / max(total, 1.0)

    guard = 0
    while share() + 1e-6 < minimum_share and guard < 100:
        receivers = [
            state
            for state in states.values()
            if state["curve"]["audience_type"] == "Prospecting"
            and state["budget"] + increment <= state["max"] + 1e-6
        ]
        donors = [
            state
            for state in states.values()
            if state["curve"]["audience_type"] != "Prospecting"
            and state["budget"] - increment >= state["min"] - 1e-6
        ]
        if not receivers or not donors:
            break
        receiver = max(
            receivers,
            key=lambda state: _interp(
                state["curve"]["points"], state["budget"] + increment, "revenue"
            )
            - _interp(state["curve"]["points"], state["budget"], "revenue"),
        )
        donor = min(
            donors,
            key=lambda state: _interp(
                state["curve"]["points"], state["budget"], "revenue"
            )
            - _interp(
                state["curve"]["points"], state["budget"] - increment, "revenue"
            ),
        )
        receiver["budget"] += increment
        donor["budget"] -= increment
        guard += 1


def run_optimizer(session: Session, request: OptimizerRequest) -> dict[str, Any]:
    curves = response_curves(session)
    if not curves:
        raise ValueError("No response curves are available")

    current_total_budget = sum(float(c["current_budget"]) for c in curves)
    states: dict[str, dict[str, Any]] = {}
    frozen_campaigns: list[dict[str, str]] = []

    for curve in curves:
        current_budget = float(curve["current_budget"])
        extrapolation_cap_applied = False

        if not curve.get("identified", False):
            min_budget = max_budget = current_budget
            frozen_campaigns.append(
                {
                    "campaign_id": curve["campaign_id"],
                    "reason": curve.get(
                        "identification_reason", "Response curve not identifiable"
                    ),
                }
            )
        else:
            raw_min = current_budget * (1 - request.max_change_pct)
            raw_max = current_budget * (1 + request.max_change_pct)

            if curve["stockout_risk"] == "HIGH":
                raw_max = min(raw_max, current_budget * 0.85)
            elif curve["stockout_risk"] == "MEDIUM":
                raw_max = min(raw_max, current_budget * 1.10)

            utilization = max(float(curve["current_utilization"]), 0.40)
            observed_min_budget = float(curve["spend_observed_min"]) / utilization
            observed_max_budget = float(curve["spend_observed_max"]) / utilization
            if raw_min < observed_min_budget:
                raw_min = observed_min_budget
                extrapolation_cap_applied = True
            if raw_max > observed_max_budget:
                raw_max = observed_max_budget
                extrapolation_cap_applied = True

            # Round inward so max-change and observed-range limits are never exceeded.
            min_budget = max(
                0.0, math.ceil(raw_min / request.increment) * request.increment
            )
            max_budget = math.floor(raw_max / request.increment) * request.increment
            if min_budget > max_budget:
                # If the discrete grid cannot represent a safe move, freeze at current.
                min_budget = max_budget = current_budget
                frozen_campaigns.append(
                    {
                        "campaign_id": curve["campaign_id"],
                        "reason": "No safe allocation increment exists inside the observed range.",
                    }
                )

        states[curve["campaign_id"]] = {
            "curve": curve,
            "budget": min_budget,
            "min": min_budget,
            "max": max_budget,
            "extrapolation_cap_applied": extrapolation_cap_applied,
        }

    _allocate_budget(states, current_total_budget, request.increment)
    _enforce_prospecting_share(
        states, request.min_prospecting_share, request.increment
    )

    def prospecting_share() -> float:
        prospecting_budget = sum(
            state["budget"]
            for state in states.values()
            if state["curve"]["audience_type"] == "Prospecting"
        )
        total_budget = sum(state["budget"] for state in states.values())
        return prospecting_budget / max(total_budget, 1.0)

    current_attributed_revenue = sum(
        float(curve["current_revenue"]) for curve in curves
    )
    current_spend = sum(float(curve["current_spend"]) for curve in curves)
    proposed_attributed_revenue = 0.0
    proposed_spend = 0.0
    current_new_customers = 0.0
    proposed_new_customers = 0.0
    items: list[dict[str, Any]] = []

    for campaign_id, state in states.items():
        curve = state["curve"]
        current_budget = float(curve["current_budget"])
        proposed_budget = float(state["budget"])
        campaign_current_spend = float(curve["current_spend"])
        campaign_current_revenue = float(curve["current_revenue"])
        campaign_proposed_spend = _interp(
            curve["points"], proposed_budget, "expected_spend"
        )
        campaign_proposed_revenue = _interp(
            curve["points"], proposed_budget, "revenue"
        )

        current_conversions = campaign_current_revenue / max(
            curve["avg_order_value"], 1.0
        )
        proposed_conversions = campaign_proposed_revenue / max(
            curve["avg_order_value"], 1.0
        )
        current_nc = current_conversions * curve["new_customer_share"]
        proposed_nc = proposed_conversions * curve["new_customer_share"]

        proposed_attributed_revenue += campaign_proposed_revenue
        proposed_spend += campaign_proposed_spend
        current_new_customers += current_nc
        proposed_new_customers += proposed_nc

        budget_delta = proposed_budget - current_budget
        if abs(budget_delta) < 1.0:
            continue

        marginal_roas, _ = _marginal_metrics(
            curve,
            min(current_budget, proposed_budget),
            max(current_budget, proposed_budget),
        )
        projected_roas = campaign_proposed_revenue / max(
            campaign_proposed_spend, 1.0
        )
        risks: list[str] = []
        if curve["stockout_risk"] in ("HIGH", "MEDIUM"):
            risks.append(f"{curve['stockout_risk']} inventory risk")
        if marginal_roas < request.target_roas:
            risks.append("Marginal ROAS below target")
        if curve["audience_type"] == "Retargeting" and proposed_budget > current_budget:
            risks.append("Retargeting concentration")
        if state["extrapolation_cap_applied"]:
            risks.append("Extrapolation blocked at observed spend boundary")

        revenue_change = campaign_proposed_revenue - campaign_current_revenue
        items.append(
            {
                "campaign_id": campaign_id,
                "platform": curve["platform"],
                "campaign_name": curve["campaign_name"],
                "audience_type": curve["audience_type"],
                "canonical_sku": curve["canonical_sku"],
                "current_budget": round(current_budget, 2),
                "proposed_budget": round(proposed_budget, 2),
                "budget_change": round(budget_delta, 2),
                "current_spend": round(campaign_current_spend, 2),
                "projected_spend": round(campaign_proposed_spend, 2),
                "current_roas": round(curve["current_roas"], 2),
                "projected_roas": round(projected_roas, 2),
                "marginal_roas": round(marginal_roas, 2),
                "projected_revenue_change": round(revenue_change, 2),
                "confidence": "HIGH" if len(risks) == 0 else "MEDIUM",
                "risk_flags": risks,
                "curve_identified": True,
                "explanation": _explanation(
                    curve,
                    current_budget,
                    proposed_budget,
                    projected_roas,
                    marginal_roas,
                    revenue_change,
                    campaign_current_spend,
                    campaign_proposed_spend,
                    state["extrapolation_cap_applied"],
                ),
            }
        )

    economics = store_economics(session)
    current_store_revenue = (
        current_attributed_revenue * economics["paid_dedup_ratio"]
        + economics["organic_daily"]
    )
    proposed_store_revenue = (
        proposed_attributed_revenue * economics["paid_dedup_ratio"]
        + economics["organic_daily"]
    )
    proposed_total_budget = sum(state["budget"] for state in states.values())
    current_roas = current_store_revenue / max(current_spend, 1.0)
    projected_roas = proposed_store_revenue / max(proposed_spend, 1.0)
    current_nc_cpa = current_spend / max(current_new_customers, 0.1)
    proposed_nc_cpa = proposed_spend / max(proposed_new_customers, 0.1)
    run_id = uuid.uuid4().hex[:12]

    session.execute(delete(Recommendation))
    session.execute(delete(ExecutionLog))
    for item in sorted(
        items, key=lambda value: abs(value["budget_change"]), reverse=True
    ):
        session.add(
            Recommendation(
                run_id=run_id,
                campaign_id=item["campaign_id"],
                platform=item["platform"],
                campaign_name=item["campaign_name"],
                audience_type=item["audience_type"],
                canonical_sku=item["canonical_sku"],
                current_budget=item["current_budget"],
                proposed_budget=item["proposed_budget"],
                budget_change=item["budget_change"],
                current_roas=item["current_roas"],
                projected_roas=item["projected_roas"],
                marginal_roas=item["marginal_roas"],
                projected_revenue_change=item["projected_revenue_change"],
                confidence=item["confidence"],
                risk_flags=json.dumps(item["risk_flags"]),
                explanation=item["explanation"],
            )
        )

    constraints = {
        "budget_preserved": abs(proposed_total_budget - current_total_budget)
        < max(1.0, request.increment),
        "blended_roas_target": projected_roas >= request.target_roas,
        "nc_cpa_target": proposed_nc_cpa <= request.max_nc_cpa,
        "prospecting_share": prospecting_share() >= request.min_prospecting_share,
        "inventory_guards": all(
            not (
                state["curve"]["stockout_risk"] == "HIGH"
                and state["budget"] > state["curve"]["current_budget"]
            )
            for state in states.values()
        ),
        "max_budget_change": all(
            abs(state["budget"] - state["curve"]["current_budget"])
            <= state["curve"]["current_budget"] * request.max_change_pct + 1e-6
            for state in states.values()
        ),
        "no_unmeasured_extrapolation": all(
            not state["curve"].get("identified", False)
            or (
                _interp(
                    state["curve"]["points"],
                    state["budget"],
                    "expected_spend",
                )
                <= float(state["curve"]["spend_observed_max"]) + 1e-6
                and _interp(
                    state["curve"]["points"],
                    state["budget"],
                    "expected_spend",
                )
                >= float(state["curve"]["spend_observed_min"]) - 1e-6
            )
            for state in states.values()
        ),
    }

    return {
        "run_id": run_id,
        "summary": {
            "current_budget": round(current_total_budget, 2),
            "proposed_budget": round(proposed_total_budget, 2),
            "current_spend": round(current_spend, 2),
            "projected_spend": round(proposed_spend, 2),
            "current_attributed_revenue": round(
                current_attributed_revenue, 2
            ),
            "projected_attributed_revenue": round(
                proposed_attributed_revenue, 2
            ),
            "current_revenue": round(current_store_revenue, 2),
            "projected_revenue": round(proposed_store_revenue, 2),
            "revenue_lift": round(
                proposed_store_revenue - current_store_revenue, 2
            ),
            "current_roas": round(current_roas, 2),
            "projected_roas": round(projected_roas, 2),
            "roas_lift_pct": round(
                (projected_roas / max(current_roas, 0.01) - 1) * 100, 1
            ),
            "current_nc_cpa": round(current_nc_cpa, 2),
            "projected_nc_cpa": round(proposed_nc_cpa, 2),
            "prospecting_share": round(prospecting_share(), 3),
            "paid_dedup_ratio": round(economics["paid_dedup_ratio"], 3),
            "organic_daily_revenue": round(economics["organic_daily"], 2),
            "frozen_campaign_count": len(frozen_campaigns),
        },
        "constraints": constraints,
        "frozen_campaigns": frozen_campaigns,
        "recommendations": sorted(
            items, key=lambda value: abs(value["budget_change"]), reverse=True
        ),
    }


def list_recommendations(session: Session) -> list[dict[str, Any]]:
    rows = session.scalars(
        select(Recommendation).order_by(Recommendation.id)
    ).all()
    return [
        {
            "id": row.id,
            "run_id": row.run_id,
            "campaign_id": row.campaign_id,
            "platform": row.platform,
            "campaign_name": row.campaign_name,
            "audience_type": row.audience_type,
            "canonical_sku": row.canonical_sku,
            "current_budget": row.current_budget,
            "proposed_budget": row.proposed_budget,
            "budget_change": row.budget_change,
            "current_roas": row.current_roas,
            "projected_roas": row.projected_roas,
            "marginal_roas": row.marginal_roas,
            "projected_revenue_change": row.projected_revenue_change,
            "confidence": row.confidence,
            "risk_flags": json.loads(row.risk_flags or "[]"),
            "explanation": row.explanation,
            "status": row.status,
            "reviewer_comment": row.reviewer_comment,
        }
        for row in rows
    ]


def review_recommendation(
    session: Session,
    recommendation_id: int,
    status: str,
    comment: str | None = None,
    adjusted_budget: float | None = None,
) -> dict[str, Any]:
    recommendation = session.get(Recommendation, recommendation_id)
    if not recommendation:
        raise ValueError("Recommendation not found")

    if adjusted_budget is not None:
        curve = next(
            (
                item
                for item in response_curves(session)
                if item["campaign_id"] == recommendation.campaign_id
            ),
            None,
        )
        if not curve or not curve.get("identified", False):
            raise ValueError("Adjusted budget is blocked because the curve is not identifiable")
        proposed_spend = _interp(curve["points"], adjusted_budget, "expected_spend")
        if proposed_spend > float(curve["spend_observed_max"]) + 1e-6 or proposed_spend < float(curve["spend_observed_min"]) - 1e-6:
            raise ValueError("Adjusted budget would extrapolate beyond historically tested spend")
        if abs(adjusted_budget - recommendation.current_budget) > recommendation.current_budget * 0.60 + 1e-6:
            raise ValueError("Adjusted budget exceeds the allowed 60% safety boundary")

        proposed_revenue = _interp(curve["points"], adjusted_budget, "revenue")
        current_revenue = float(curve["current_revenue"])
        current_spend = float(curve["current_spend"])
        marginal_roas, _ = _marginal_metrics(
            curve,
            min(recommendation.current_budget, adjusted_budget),
            max(recommendation.current_budget, adjusted_budget),
        )
        projected_roas = proposed_revenue / max(proposed_spend, 1.0)
        revenue_change = proposed_revenue - current_revenue
        risks: list[str] = []
        if curve["stockout_risk"] in ("HIGH", "MEDIUM"):
            risks.append(f"{curve['stockout_risk']} inventory risk")
        if marginal_roas < 4.0:
            risks.append("Marginal ROAS below target")

        recommendation.proposed_budget = float(adjusted_budget)
        recommendation.budget_change = (
            recommendation.proposed_budget - recommendation.current_budget
        )
        recommendation.projected_roas = projected_roas
        recommendation.marginal_roas = marginal_roas
        recommendation.projected_revenue_change = revenue_change
        recommendation.risk_flags = json.dumps(risks)
        recommendation.confidence = "HIGH" if not risks else "MEDIUM"
        recommendation.explanation = _explanation(
            curve,
            recommendation.current_budget,
            recommendation.proposed_budget,
            projected_roas,
            marginal_roas,
            revenue_change,
            current_spend,
            proposed_spend,
        )
        recommendation.reviewer_comment = (comment or "") + " Adjusted and recalculated by reviewer."
    else:
        recommendation.reviewer_comment = comment

    recommendation.status = status
    recommendation.reviewed_at = datetime.now(UTC).replace(tzinfo=None)
    return {
        "id": recommendation.id,
        "status": recommendation.status,
        "proposed_budget": recommendation.proposed_budget,
        "projected_roas": recommendation.projected_roas,
        "marginal_roas": recommendation.marginal_roas,
    }


def execute_approved(session: Session) -> dict[str, Any]:
    approved = session.scalars(
        select(Recommendation).where(Recommendation.status == "APPROVED")
    ).all()
    payloads: list[dict[str, Any]] = []
    for recommendation in approved:
        payload = {
            "platform": recommendation.platform.upper(),
            "campaign_id": recommendation.campaign_id,
            "current_daily_budget": round(recommendation.current_budget, 2),
            "new_daily_budget": round(recommendation.proposed_budget, 2),
            "currency": "USD",
            "status": "APPROVED",
            "execution_mode": "STUBBED",
        }
        existing = session.scalar(
            select(ExecutionLog).where(
                ExecutionLog.recommendation_id == recommendation.id
            )
        )
        if not existing:
            session.add(
                ExecutionLog(
                    recommendation_id=recommendation.id,
                    platform=recommendation.platform,
                    campaign_id=recommendation.campaign_id,
                    payload=json.dumps(payload),
                    status="READY",
                )
            )
        payloads.append(payload)
    return {"executed": len(payloads), "payloads": payloads}
