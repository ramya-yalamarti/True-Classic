from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from sklearn.compose import ColumnTransformer
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBRegressor

from ..models import CampaignPerformance, Inventory, ModelRun, ShopifyDaily
from .data_generator import PROFILE_BY_ID


NUMERIC_FEATURES = [
    "spend",
    "budget",
    "budget_change_pct",
    "day_of_week",
    "day_index",
    "lag_1_revenue",
    "lag_7_revenue",
    "rolling_7_revenue",
    "rolling_14_roas",
    "rolling_7_ctr",
    "rolling_7_cvr",
    "rolling_7_new_customer_share",
    "rolling_7_utilization",
    "rolling_7_frequency",
    "rolling_7_lost_share",
]
CATEGORICAL_FEATURES = [
    "platform",
    "campaign_type",
    "audience_type",
    "canonical_sku",
]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
MODEL_NAME = "XGBoost Revenue Regressor v2 (lagged features)"


@dataclass
class ModelBundle:
    pipeline: Pipeline
    lower_residual: float
    upper_residual: float
    metrics: dict[str, float]


_MODEL_BUNDLE: ModelBundle | None = None


def _to_frame(session: Session) -> pd.DataFrame:
    rows = session.scalars(
        select(CampaignPerformance).order_by(CampaignPerformance.date)
    ).all()
    if not rows:
        raise ValueError(
            "No ingested campaign data is available. Load sample data first."
        )
    df = pd.DataFrame(
        [
            {
                "date": r.date,
                "platform": r.platform,
                "campaign_id": r.campaign_id,
                "campaign_name": r.campaign_name,
                "campaign_type": r.campaign_type,
                "audience_type": r.audience_type,
                "canonical_sku": r.canonical_sku,
                "budget": r.budget,
                "spend": r.spend,
                "impressions": r.impressions,
                "clicks": r.clicks,
                "conversions": r.conversions,
                "new_customers": r.new_customers,
                "attributed_revenue": r.attributed_revenue,
                "frequency": r.frequency,
                "lost_impression_share_budget": r.lost_impression_share_budget,
                "data_quality_status": r.data_quality_status,
            }
            for r in rows
        ]
    )
    df["date"] = pd.to_datetime(df["date"])
    df["day_of_week"] = df["date"].dt.dayofweek
    df["day_index"] = (df["date"] - df["date"].min()).dt.days
    return df


def _safe_div_series(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    return numerator / denominator.replace(0, np.nan)


def _engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create only features available before the revenue outcome is observed."""
    out = df.sort_values(["campaign_id", "date"]).copy()
    out["row_roas"] = _safe_div_series(
        out["attributed_revenue"], out["spend"]
    )
    out["row_ctr"] = _safe_div_series(out["clicks"], out["impressions"])
    out["row_cvr"] = _safe_div_series(out["conversions"], out["clicks"])
    out["row_new_customer_share"] = _safe_div_series(
        out["new_customers"], out["conversions"]
    )
    out["row_utilization"] = _safe_div_series(out["spend"], out["budget"])

    grouped = out.groupby("campaign_id", group_keys=False)
    out["budget_change_pct"] = grouped["budget"].pct_change().fillna(0.0)
    out["lag_1_revenue"] = grouped["attributed_revenue"].shift(1)
    out["lag_7_revenue"] = grouped["attributed_revenue"].shift(7)

    def shifted_roll(column: str, window: int) -> pd.Series:
        return grouped[column].transform(
            lambda values: values.shift(1).rolling(window, min_periods=3).mean()
        )

    out["rolling_7_revenue"] = shifted_roll("attributed_revenue", 7)
    out["rolling_14_roas"] = shifted_roll("row_roas", 14)
    out["rolling_7_ctr"] = shifted_roll("row_ctr", 7)
    out["rolling_7_cvr"] = shifted_roll("row_cvr", 7)
    out["rolling_7_new_customer_share"] = shifted_roll(
        "row_new_customer_share", 7
    )
    out["rolling_7_utilization"] = shifted_roll("row_utilization", 7)
    out["rolling_7_frequency"] = shifted_roll("frequency", 7)
    out["rolling_7_lost_share"] = shifted_roll(
        "lost_impression_share_budget", 7
    )

    out = out.replace([np.inf, -np.inf], np.nan)
    return out.dropna(subset=FEATURES + ["attributed_revenue"]).copy()


def _safe_mape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    denominator = np.clip(np.abs(y_true), 1.0, None)
    return float(np.mean(np.abs((y_true - y_pred) / denominator)) * 100)


def train_model(session: Session) -> dict[str, Any]:
    global _MODEL_BUNDLE
    raw = _to_frame(session)
    df = _engineer_features(raw).sort_values("date").reset_index(drop=True)
    if len(df) < 200:
        raise ValueError("Not enough feature-complete rows to train the forecast model")

    cutoff = df["date"].quantile(0.80)
    train = df[df["date"] <= cutoff].copy()
    valid = df[df["date"] > cutoff].copy()
    if len(valid) < 40:
        split = int(len(df) * 0.8)
        train, valid = df.iloc[:split].copy(), df.iloc[split:].copy()

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), NUMERIC_FEATURES),
            (
                "cat",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                CATEGORICAL_FEATURES,
            ),
        ],
        remainder="drop",
    )
    estimator = XGBRegressor(
        n_estimators=220,
        max_depth=4,
        learning_rate=0.04,
        subsample=0.86,
        colsample_bytree=0.88,
        objective="reg:squarederror",
        reg_lambda=1.6,
        random_state=42,
        n_jobs=2,
    )
    pipeline = Pipeline([("preprocessor", preprocessor), ("model", estimator)])
    pipeline.fit(train[FEATURES], train["attributed_revenue"])
    predictions = np.maximum(pipeline.predict(valid[FEATURES]), 0)
    actual = valid["attributed_revenue"].to_numpy()
    residuals = actual - predictions
    lower_residual = float(np.quantile(residuals, 0.10))
    upper_residual = float(np.quantile(residuals, 0.90))
    mae = float(mean_absolute_error(actual, predictions))
    mape = _safe_mape(actual, predictions)
    r2 = float(r2_score(actual, predictions))

    metrics = {
        "mae": round(mae, 2),
        "mape": round(mape, 2),
        "r2": round(r2, 3),
        "train_rows": int(len(train)),
        "validation_rows": int(len(valid)),
    }
    _MODEL_BUNDLE = ModelBundle(
        pipeline=pipeline,
        lower_residual=lower_residual,
        upper_residual=upper_residual,
        metrics=metrics,
    )

    session.execute(delete(ModelRun))
    session.add(
        ModelRun(
            model_name=MODEL_NAME,
            train_rows=len(train),
            validation_rows=len(valid),
            mae=mae,
            mape=mape,
            r2=r2,
            lower_residual=lower_residual,
            upper_residual=upper_residual,
            feature_summary=", ".join(FEATURES),
        )
    )
    return {
        "model_name": MODEL_NAME,
        "metrics": metrics,
        "prediction_interval": "80% empirical residual interval",
        "features": FEATURES,
        "validation_design": "time-based holdout; lagged and rolling features only",
    }


def _ensure_model(session: Session) -> ModelBundle:
    global _MODEL_BUNDLE
    if _MODEL_BUNDLE is None:
        train_model(session)
    assert _MODEL_BUNDLE is not None
    return _MODEL_BUNDLE


def _campaign_context(
    raw_df: pd.DataFrame,
    engineered_df: pd.DataFrame,
    campaign_id: str,
) -> dict[str, Any]:
    group = raw_df[
        raw_df["campaign_id"] == campaign_id
    ].sort_values("date")

    feature_group = engineered_df[
        engineered_df["campaign_id"] == campaign_id
    ].sort_values("date")

    if group.empty or feature_group.empty:
        raise ValueError(f"Campaign {campaign_id} was not found")

    latest = group.iloc[-1]
    feature_latest = feature_group.iloc[-1]

    # Use only the latest continuous configured-budget period.
    # A fixed 14-day window could combine records from two different
    # budget settings and create an inconsistent baseline.
    latest_budget = float(latest["budget"])

    same_budget = np.isclose(
        group["budget"].to_numpy(dtype=float),
        latest_budget,
        rtol=0.0,
        atol=max(0.01, abs(latest_budget) * 1e-6),
    )

    regime_start = 0

    # Move backwards until the previous budget regime is reached.
    for position in range(len(group) - 1, -1, -1):
        if not same_budget[position]:
            regime_start = position + 1
            break

    recent = group.iloc[regime_start:].copy()

    # Safety fallback for unexpected data.
    if recent.empty:
        recent = group.tail(1).copy()

    avg = recent.mean(numeric_only=True)

    return {
        "group": group,
        "recent": recent,
        "latest": latest,
        "feature_latest": feature_latest,
        "avg": avg,

        # Average spend during the latest active budget period.
        "current_spend": float(avg["spend"]),

        # Latest configured campaign budget.
        "current_budget": latest_budget,

        # Average revenue during the same budget period.
        "current_revenue": float(avg["attributed_revenue"]),

        "current_roas": float(
            avg["attributed_revenue"] / max(avg["spend"], 1.0)
        ),

        "avg_order_value": float(
            avg["attributed_revenue"]
            / max(avg["conversions"], 0.2)
        ),

        "new_customer_share": float(
            avg["new_customers"]
            / max(avg["conversions"], 0.2)
        ),
    }


def _scenario_row(
    context: dict[str, Any],
    date: pd.Timestamp,
    spend: float,
    budget: float,
    df_min_date: pd.Timestamp,
    lag_1_revenue: float,
) -> dict[str, Any]:
    latest = context["latest"]
    base = context["feature_latest"]
    previous_budget = max(float(context["current_budget"]), 1.0)
    return {
        "spend": float(spend),
        "budget": float(budget),
        "budget_change_pct": float(budget / previous_budget - 1.0),
        "day_of_week": int(date.dayofweek),
        "day_index": int((date - df_min_date).days),
        "lag_1_revenue": float(lag_1_revenue),
        "lag_7_revenue": float(base["lag_7_revenue"]),
        "rolling_7_revenue": float(base["rolling_7_revenue"]),
        "rolling_14_roas": float(base["rolling_14_roas"]),
        "rolling_7_ctr": float(base["rolling_7_ctr"]),
        "rolling_7_cvr": float(base["rolling_7_cvr"]),
        "rolling_7_new_customer_share": float(
            base["rolling_7_new_customer_share"]
        ),
        "rolling_7_utilization": float(base["rolling_7_utilization"]),
        "rolling_7_frequency": float(base["rolling_7_frequency"]),
        "rolling_7_lost_share": float(base["rolling_7_lost_share"]),
        "platform": latest["platform"],
        "campaign_type": latest["campaign_type"],
        "audience_type": latest["audience_type"],
        "canonical_sku": latest["canonical_sku"],
    }


def _predict_campaign_daily(
    bundle: ModelBundle,
    raw_df: pd.DataFrame,
    engineered_df: pd.DataFrame,
    campaign_id: str,
    days: int,
) -> tuple[dict[str, Any], pd.DatetimeIndex, np.ndarray]:
    context = _campaign_context(raw_df, engineered_df, campaign_id)
    future_dates = pd.date_range(
        raw_df["date"].max() + pd.Timedelta(1, unit="D"), periods=days, freq="D"
    )
    utilization = float(
        np.clip(
            context["recent"]["spend"].sum()
            / max(context["recent"]["budget"].sum(), 1.0),
            0.40,
            1.08,
        )
    )
    budget = context["current_budget"]
    spend = budget * utilization
    lag_1 = float(context["group"].iloc[-1]["attributed_revenue"])
    rows: list[dict[str, Any]] = []
    raw_predictions: list[float] = []
    for dt in future_dates:
        row = _scenario_row(
            context,
            dt,
            spend,
            budget,
            raw_df["date"].min(),
            lag_1,
        )
        pred = float(max(bundle.pipeline.predict(pd.DataFrame([row]))[0], 0.0))
        rows.append(row)
        raw_predictions.append(pred)
        lag_1 = pred

    predictions = np.array(raw_predictions, dtype=float)
    # Calibration is deliberately bounded. It corrects model level to recent
    # campaign performance without changing the learned temporal/spend pattern.
    model_baseline = float(np.mean(predictions))
    calibration = context["current_revenue"] / max(model_baseline, 1.0)
    calibration = float(np.clip(calibration, 0.75, 1.30))
    return context, future_dates, predictions * calibration


def store_economics(session: Session) -> dict[str, float]:
    rows = session.scalars(select(ShopifyDaily).order_by(ShopifyDaily.date)).all()
    if not rows:
        return {
            "paid_dedup_ratio": 1.0,
            "organic_daily": 0.0,
            "organic_share": 0.0,
        }
    recent = rows[-14:]
    campaign_attributed = sum(r.campaign_attributed_revenue for r in recent)
    paid = sum(r.paid_revenue for r in recent)
    organic = sum(r.organic_revenue for r in recent)
    total = paid + organic
    return {
        "paid_dedup_ratio": float(paid / max(campaign_attributed, 1.0)),
        "organic_daily": float(organic / max(len(recent), 1)),
        "organic_share": float(organic / max(total, 1.0)),
    }


def forecast(session: Session, days: int = 7) -> dict[str, Any]:
    bundle = _ensure_model(session)
    raw = _to_frame(session)
    engineered = _engineer_features(raw)
    inventory = {
        i.canonical_sku: i for i in session.scalars(select(Inventory)).all()
    }
    results: list[dict[str, Any]] = []
    total_attributed_revenue = total_spend = total_new_customers = 0.0

    for campaign_id in sorted(raw["campaign_id"].unique()):
        context, future_dates, predictions = _predict_campaign_daily(
            bundle, raw, engineered, campaign_id, days
        )
        daily = []
        for dt, pred in zip(future_dates, predictions):
            lower = max(0.0, pred + bundle.lower_residual)
            upper = max(lower, pred + bundle.upper_residual)
            daily.append(
                {
                    "date": dt.strftime("%Y-%m-%d"),
                    "revenue": round(float(pred), 2),
                    "lower": round(float(lower), 2),
                    "upper": round(float(upper), 2),
                }
            )

        forecast_revenue = float(np.sum(predictions))
        utilization = float(
            np.clip(
                context["recent"]["spend"].sum()
                / max(context["recent"]["budget"].sum(), 1.0),
                0.40,
                1.08,
            )
        )
        forecast_spend = context["current_budget"] * utilization * days
        conversions = forecast_revenue / max(context["avg_order_value"], 1.0)
        new_customers = conversions * context["new_customer_share"]
        latest = context["latest"]
        inv = inventory.get(str(latest["canonical_sku"]))
        confidence = (
            "HIGH"
            if bundle.metrics["mape"] <= 15
            else "MEDIUM"
            if bundle.metrics["mape"] <= 25
            else "LOW"
        )
        results.append(
            {
                "campaign_id": campaign_id,
                "campaign_name": latest["campaign_name"],
                "platform": latest["platform"],
                "campaign_type": latest["campaign_type"],
                "audience_type": latest["audience_type"],
                "canonical_sku": latest["canonical_sku"],
                "forecast_spend": round(forecast_spend, 2),
                "forecast_revenue": round(forecast_revenue, 2),
                "forecast_roas": round(
                    forecast_revenue / max(forecast_spend, 1.0), 2
                ),
                "forecast_conversions": round(conversions, 1),
                "forecast_new_customers": round(new_customers, 1),
                "forecast_nc_cpa": round(
                    forecast_spend / max(new_customers, 0.1), 2
                ),
                "confidence": confidence,
                "stockout_risk": inv.stockout_risk if inv else "UNKNOWN",
                "daily": daily,
            }
        )
        total_attributed_revenue += forecast_revenue
        total_spend += forecast_spend
        total_new_customers += new_customers

    economics = store_economics(session)
    forecast_paid_store_revenue = (
        total_attributed_revenue * economics["paid_dedup_ratio"]
    )
    forecast_organic_revenue = economics["organic_daily"] * days
    forecast_store_revenue = (
        forecast_paid_store_revenue + forecast_organic_revenue
    )

    run = session.scalar(select(ModelRun).order_by(ModelRun.id.desc()))
    return {
        "model": {
            "name": run.model_name if run else MODEL_NAME,
            "mae": round(run.mae, 2) if run else bundle.metrics["mae"],
            "mape": round(run.mape, 2) if run else bundle.metrics["mape"],
            "r2": round(run.r2, 3) if run else bundle.metrics["r2"],
            "interval": "80% empirical residual interval",
            "validation_design": "time-based holdout; no same-day outcome features",
        },
        "summary": {
            "days": days,
            "forecast_spend": round(total_spend, 2),
            "forecast_attributed_revenue": round(total_attributed_revenue, 2),
            "forecast_paid_store_revenue": round(
                forecast_paid_store_revenue, 2
            ),
            "forecast_organic_revenue": round(forecast_organic_revenue, 2),
            "forecast_store_revenue": round(forecast_store_revenue, 2),
            "forecast_revenue": round(forecast_store_revenue, 2),
            "forecast_roas": round(
                forecast_store_revenue / max(total_spend, 1.0), 2
            ),
            "forecast_attributed_roas": round(
                total_attributed_revenue / max(total_spend, 1.0), 2
            ),
            "forecast_new_customers": round(total_new_customers, 1),
            "forecast_nc_cpa": round(
                total_spend / max(total_new_customers, 0.1), 2
            ),
        },
        "campaigns": results,
    }


def _fit_response(
    spend: np.ndarray,
    revenue: np.ndarray,
) -> tuple[float | None, float | None, bool, dict[str, float | str]]:
    """Fit revenue = vmax*s/(half_spend+s), refusing unidentifiable data."""
    spend = np.asarray(spend, dtype=float)
    revenue = np.asarray(revenue, dtype=float)
    mask = np.isfinite(spend) & np.isfinite(revenue) & (spend > 0) & (revenue >= 0)
    spend = spend[mask]
    revenue = revenue[mask]
    cv = float(spend.std(ddof=0) / max(spend.mean(), 1e-9)) if len(spend) else 0.0
    diagnostics: dict[str, float | str] = {
        "spend_cv": cv,
        "observations": float(len(spend)),
    }
    if cv < 0.15:
        diagnostics["reason"] = (
            f"Spend varies by only {cv * 100:.1f}%; curve is not identifiable."
        )
        return None, None, False, diagnostics
    if len(spend) < 30:
        diagnostics["reason"] = "Fewer than 30 observations; curve is not identifiable."
        return None, None, False, diagnostics

    def model(s: np.ndarray, vmax: float, half_spend: float) -> np.ndarray:
        return vmax * s / (half_spend + s)

    lower_vmax = max(float(revenue.max()), 1.0)
    p0_vmax = max(float(revenue.mean() * 2.5), lower_vmax * 1.20)
    p0_half = max(float(spend.mean() * 1.5), 1.0)
    try:
        (vmax, half_spend), _ = curve_fit(
            model,
            spend,
            revenue,
            p0=[p0_vmax, p0_half],
            bounds=(
                [lower_vmax, max(spend.mean() * 0.20, 1.0)],
                [lower_vmax * 20.0, spend.mean() * 6.0],
            ),
            maxfev=8000,
        )
    except Exception as exc:
        diagnostics["reason"] = f"Curve fitting failed: {exc}"
        return None, None, False, diagnostics

    fitted = model(spend, float(vmax), float(half_spend))
    fit_r2 = float(r2_score(revenue, fitted))
    fit_mape = _safe_mape(revenue, fitted)
    diagnostics.update(
        {
            "fit_r2": fit_r2,
            "fit_mape": fit_mape,
            "reason": "Identified from observed spend variation.",
        }
    )
    return float(vmax), float(half_spend), True, diagnostics


def response_curves(session: Session) -> list[dict[str, Any]]:
    """Fit campaign response curves and calibrate them to the XGBoost baseline.

    Curve shape is measured from campaign history. XGBoost supplies the next-seven-day
    baseline level. The optimizer therefore uses both modeling paths rather than relying
    on hand-coded saturation constants.
    """
    bundle = _ensure_model(session)
    raw = _to_frame(session)
    engineered = _engineer_features(raw)
    inventory = {
        i.canonical_sku: i for i in session.scalars(select(Inventory)).all()
    }
    curves: list[dict[str, Any]] = []

    for campaign_id in sorted(raw["campaign_id"].unique()):
        context = _campaign_context(raw, engineered, campaign_id)
        latest = context["latest"]
        current_spend = max(float(context["current_spend"]), 1.0)
        current_budget = max(float(context["current_budget"]), 1.0)
        utilization = float(
            np.clip(
                context["recent"]["spend"].sum()
                / max(context["recent"]["budget"].sum(), 1.0),
                0.40,
                1.08,
            )
        )
        observed_spend = context["group"]["spend"].to_numpy(dtype=float)
        observed_revenue = context["group"]["attributed_revenue"].to_numpy(
            dtype=float
        )
        fitted_vmax, fitted_half, identified, diagnostics = _fit_response(
            observed_spend, observed_revenue
        )
        observed_min = float(np.nanmin(observed_spend))
        observed_max = float(np.nanmax(observed_spend))

        _, _, baseline_predictions = _predict_campaign_daily(
            bundle, raw, engineered, campaign_id, 7
        )
        forecast_daily_baseline = float(np.mean(baseline_predictions))

        inv = inventory.get(str(latest["canonical_sku"]))
        stockout_risk = inv.stockout_risk if inv else "UNKNOWN"
        truth = PROFILE_BY_ID.get(campaign_id)

        points: list[dict[str, Any]] = []
        calibration = 1.0
        if identified and fitted_vmax is not None and fitted_half is not None:
            raw_at_current = fitted_vmax * current_spend / (
                fitted_half + current_spend
            )
            calibration = float(
                np.clip(
                    forecast_daily_baseline / max(raw_at_current, 1.0),
                    0.70,
                    1.35,
                )
            )
            decision_vmax = fitted_vmax * calibration
            multipliers = np.round(np.linspace(0.40, 1.60, 25), 3)
            previous_spend = previous_revenue = None
            for multiplier in multipliers:
                budget = float(current_budget * multiplier)
                expected_spend = float(max(budget * utilization, 0.0))
                revenue = float(
                    decision_vmax
                    * expected_spend
                    / (fitted_half + expected_spend)
                )
                marginal_roas = None
                if previous_spend is not None:
                    marginal_roas = (revenue - previous_revenue) / max(
                        expected_spend - previous_spend, 1.0
                    )
                points.append(
                    {
                        "budget": round(budget, 2),
                        "expected_spend": round(expected_spend, 2),
                        "spend": round(expected_spend, 2),
                        "revenue": round(revenue, 2),
                        "roas": round(revenue / max(expected_spend, 1.0), 2),
                        "marginal_roas": round(marginal_roas, 2)
                        if marginal_roas is not None
                        else None,
                        "extrapolated": bool(
                            expected_spend < observed_min
                            or expected_spend > observed_max
                        ),
                    }
                )
                previous_spend, previous_revenue = expected_spend, revenue
        else:
            # No fabricated curve: expose only the current operating point.
            points = [
                {
                    "budget": round(current_budget, 2),
                    "expected_spend": round(current_spend, 2),
                    "spend": round(current_spend, 2),
                    "revenue": round(forecast_daily_baseline, 2),
                    "roas": round(
                        forecast_daily_baseline / max(current_spend, 1.0), 2
                    ),
                    "marginal_roas": None,
                    "extrapolated": False,
                }
            ]

        truth_vmax = float(truth.vmax) if truth else None
        truth_half = float(truth.half_spend) if truth else None
        curves.append(
            {
                "campaign_id": campaign_id,
                "campaign_name": latest["campaign_name"],
                "platform": latest["platform"],
                "audience_type": latest["audience_type"],
                "canonical_sku": latest["canonical_sku"],
                "current_budget": round(current_budget, 2),
                "current_spend": round(current_spend, 2),
                "current_utilization": round(utilization, 3),
                "current_revenue": round(forecast_daily_baseline, 2),
                "current_roas": round(
                    forecast_daily_baseline / max(current_spend, 1.0), 2
                ),
                "avg_order_value": round(context["avg_order_value"], 2),
                "new_customer_share": round(context["new_customer_share"], 3),
                "stockout_risk": stockout_risk,
                "days_of_inventory": inv.days_of_inventory if inv else None,
                "identified": bool(identified),
                "identification_reason": str(diagnostics.get("reason", "")),
                "observations": int(diagnostics.get("observations", 0)),
                "spend_cv": round(float(diagnostics.get("spend_cv", 0.0)), 3),
                "spend_observed_min": round(observed_min, 2),
                "spend_observed_max": round(observed_max, 2),
                "fit_r2": round(float(diagnostics.get("fit_r2", 0.0)), 3)
                if identified
                else None,
                "fit_mape": round(float(diagnostics.get("fit_mape", 0.0)), 2)
                if identified
                else None,
                "fitted_vmax": round(float(fitted_vmax), 2)
                if fitted_vmax is not None
                else None,
                "fitted_half_spend": round(float(fitted_half), 2)
                if fitted_half is not None
                else None,
                "forecast_calibration": round(calibration, 3),
                "truth_vmax": round(truth_vmax, 2)
                if truth_vmax is not None
                else None,
                "truth_half_spend": round(truth_half, 2)
                if truth_half is not None
                else None,
                "vmax_recovery_error_pct": round(
                    abs(float(fitted_vmax) - truth_vmax)
                    / max(truth_vmax, 1.0)
                    * 100,
                    1,
                )
                if fitted_vmax is not None and truth_vmax is not None
                else None,
                "half_spend_recovery_error_pct": round(
                    abs(float(fitted_half) - truth_half)
                    / max(truth_half, 1.0)
                    * 100,
                    1,
                )
                if fitted_half is not None and truth_half is not None
                else None,
                "points": points,
            }
        )
    return curves
