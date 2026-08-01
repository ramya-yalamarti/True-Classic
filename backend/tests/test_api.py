from __future__ import annotations

from itertools import product
from math import isfinite
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.database import session_scope
from app.main import app
from app.models import CampaignPerformance
from app.services.optimizer import _allocate_budget, _interp

client = TestClient(app)

DEFAULT_OPTIMIZER = {
    "target_roas": 4.0,
    "max_nc_cpa": 55.0,
    "max_change_pct": 0.25,
    "min_prospecting_share": 0.35,
    "increment": 100,
}


def setup_module() -> None:
    client.post("/api/demo/reset")
    loaded = client.post("/api/ingestion/load-samples")
    assert loaded.status_code == 200, loaded.text
    trained = client.post("/api/forecast/train")
    assert trained.status_code == 200, trained.text


def _assert_finite_json(value) -> None:
    if isinstance(value, dict):
        for child in value.values():
            _assert_finite_json(child)
    elif isinstance(value, list):
        for child in value:
            _assert_finite_json(child)
    elif isinstance(value, float):
        assert isfinite(value), f"Non-finite JSON value: {value}"


def test_end_to_end_pipeline() -> None:
    ingestion = client.post("/api/ingestion/load-samples")
    assert ingestion.status_code == 200, ingestion.text
    body = ingestion.json()
    assert body["rows_loaded"] > 800
    assert body["duplicates_removed"] == 3
    assert body["missing_values_imputed"] >= 4
    assert body["date_gaps"] >= 5
    assert body["store_days_loaded"] == 120

    trained = client.post("/api/forecast/train")
    assert trained.status_code == 200, trained.text
    assert trained.json()["metrics"]["validation_rows"] > 100
    assert "lagged" in trained.json()["validation_design"]

    forecast = client.get("/api/forecast/results?days=7")
    assert forecast.status_code == 200, forecast.text
    forecast_body = forecast.json()
    assert len(forecast_body["campaigns"]) == 8
    assert forecast_body["summary"]["forecast_store_revenue"] > 0
    assert forecast_body["summary"]["forecast_attributed_revenue"] > 0

    optimize = client.post("/api/optimizer/run", json=DEFAULT_OPTIMIZER)
    assert optimize.status_code == 200, optimize.text
    result = optimize.json()
    assert abs(
        result["summary"]["current_budget"]
        - result["summary"]["proposed_budget"]
    ) < 101
    assert result["summary"]["current_budget"] != result["summary"]["current_spend"]
    assert result["constraints"]["inventory_guards"] is True
    assert result["constraints"]["max_budget_change"] is True
    assert result["constraints"]["no_unmeasured_extrapolation"] is True
    assert len(result["recommendations"]) >= 2

    recommendations = client.get("/api/recommendations").json()["recommendations"]
    assert recommendations
    rec_id = recommendations[0]["id"]
    approved = client.post(
        f"/api/recommendations/{rec_id}/approve",
        json={"comment": "Approved in automated test"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "APPROVED"

    executed = client.post("/api/recommendations/execute")
    assert executed.status_code == 200
    assert executed.json()["executed"] == 1
    payload = executed.json()["payloads"][0]
    assert payload["execution_mode"] == "STUBBED"
    assert payload["current_daily_budget"] != recommendations[0].get(
        "current_spend", -1
    )


def test_curves_are_identified_and_recover_planted_truth() -> None:
    curves = client.get("/api/forecast/curves")
    assert curves.status_code == 200, curves.text
    rows = curves.json()["curves"]
    assert len(rows) == 8
    for curve in rows:
        assert curve["identified"] is True, curve["identification_reason"]
        assert curve["spend_cv"] >= 0.15
        assert curve["fit_r2"] >= 0.75
        assert curve["vmax_recovery_error_pct"] < 25
        assert curve["half_spend_recovery_error_pct"] < 25
        assert curve["spend_observed_max"] > curve["spend_observed_min"]
        # Monotone diminishing ROAS is visible in the fitted curve.
        roas = [point["roas"] for point in curve["points"]]
        assert all(roas[i] >= roas[i + 1] - 0.02 for i in range(len(roas) - 1))


def test_recovers_planted_platform_overclaim() -> None:
    """Planted Meta 1.13x and Google 1.06x biases are recoverable."""
    with session_scope() as session:
        rows = session.execute(
            select(
                CampaignPerformance.platform,
                func.sum(CampaignPerformance.platform_revenue),
                func.sum(CampaignPerformance.attributed_revenue),
            ).group_by(CampaignPerformance.platform)
        ).all()
    recovered = {
        platform: platform_revenue / attributed_revenue
        for platform, platform_revenue, attributed_revenue in rows
    }
    assert abs(recovered["Meta"] - 1.13) / 1.13 < 0.25
    assert abs(recovered["Google"] - 1.06) / 1.06 < 0.25


def test_store_ledger_makes_blended_roas_source_of_truth() -> None:
    summary = client.get("/api/dashboard/summary").json()["kpis"]
    assert summary["platform_reported_revenue"] > summary["store_total_revenue"]
    assert summary["platform_reported_roas"] > summary["blended_roas"]
    assert 0.15 <= summary["organic_share"] <= 0.25
    assert summary["attribution_gap"] > 0


def test_budget_envelope_and_safety_constraints() -> None:
    result = client.post("/api/optimizer/run", json=DEFAULT_OPTIMIZER).json()
    assert abs(result["summary"]["current_budget"] - result["summary"]["proposed_budget"]) < 101
    for recommendation in result["recommendations"]:
        assert abs(recommendation["budget_change"]) <= (
            recommendation["current_budget"] * 0.25 + 0.01
        )
    assert all(result["constraints"].values())


def test_allocator_matches_brute_force_on_concave_grid() -> None:
    def curve(campaign_id: str, revenues: list[float]) -> dict:
        return {
            "campaign_id": campaign_id,
            "points": [
                {
                    "budget": budget,
                    "expected_spend": budget,
                    "revenue": revenue,
                }
                for budget, revenue in zip([0, 100, 200, 300, 400], revenues)
            ],
        }

    curves = {
        "A": curve("A", [0, 500, 850, 1100, 1260]),
        "B": curve("B", [0, 430, 760, 1000, 1160]),
        "C": curve("C", [0, 390, 700, 920, 1070]),
    }
    states = {
        key: {"curve": value, "budget": 0.0, "min": 0.0, "max": 400.0}
        for key, value in curves.items()
    }
    remaining = _allocate_budget(states, total_budget=500.0, increment=100.0)
    assert remaining == 0
    greedy_revenue = sum(
        _interp(state["curve"]["points"], state["budget"], "revenue")
        for state in states.values()
    )

    brute_force_best = -1.0
    for a, b, c in product(range(0, 501, 100), repeat=3):
        if a + b + c != 500 or max(a, b, c) > 400:
            continue
        revenue = (
            _interp(curves["A"]["points"], a, "revenue")
            + _interp(curves["B"]["points"], b, "revenue")
            + _interp(curves["C"]["points"], c, "revenue")
        )
        brute_force_best = max(brute_force_best, revenue)
    assert abs(greedy_revenue - brute_force_best) < 1e-6


def test_api_never_returns_nan() -> None:
    endpoints = [
        "/api/dashboard/summary",
        "/api/ingestion/issues",
        "/api/forecast/results?days=7",
        "/api/forecast/curves",
        "/api/recommendations",
    ]
    for endpoint in endpoints:
        response = client.get(endpoint)
        assert response.status_code == 200, response.text
        _assert_finite_json(response.json())
    optimizer = client.post("/api/optimizer/run", json=DEFAULT_OPTIMIZER)
    assert optimizer.status_code == 200, optimizer.text
    _assert_finite_json(optimizer.json())


def test_issue_registry_is_populated() -> None:
    issues = client.get("/api/ingestion/issues")
    assert issues.status_code == 200
    body = issues.json()
    assert body["counts"].get("DUPLICATE", 0) >= 1
    assert body["counts"].get("DATE_GAP", 0) >= 1
    assert body["counts"].get("ATTRIBUTION_CONFLICT", 0) >= 1
