from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Optional

from sqlalchemy import Date, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def _utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class CampaignPerformance(Base):
    __tablename__ = "campaign_performance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    platform: Mapped[str] = mapped_column(String(24), index=True)
    campaign_id: Mapped[str] = mapped_column(String(64), index=True)
    campaign_name: Mapped[str] = mapped_column(String(160))
    campaign_type: Mapped[str] = mapped_column(String(64))
    audience_type: Mapped[str] = mapped_column(String(64))
    source_sku: Mapped[str] = mapped_column(String(96))
    canonical_sku: Mapped[str] = mapped_column(String(96), index=True)
    budget: Mapped[float] = mapped_column(Float)
    spend: Mapped[float] = mapped_column(Float)
    impressions: Mapped[float] = mapped_column(Float)
    clicks: Mapped[float] = mapped_column(Float)
    conversions: Mapped[float] = mapped_column(Float)
    new_customers: Mapped[float] = mapped_column(Float)
    platform_revenue: Mapped[float] = mapped_column(Float)
    attributed_revenue: Mapped[float] = mapped_column(Float)
    frequency: Mapped[float] = mapped_column(Float, default=0.0)
    lost_impression_share_budget: Mapped[float] = mapped_column(Float, default=0.0)
    attribution_model: Mapped[str] = mapped_column(String(80))
    data_quality_status: Mapped[str] = mapped_column(String(160), default="OK")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


class DataIssue(Base):
    __tablename__ = "data_issues"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    issue_type: Mapped[str] = mapped_column(String(80), index=True)
    severity: Mapped[str] = mapped_column(String(24))
    platform: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    campaign_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    row_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


class Inventory(Base):
    __tablename__ = "inventory"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    canonical_sku: Mapped[str] = mapped_column(String(96), unique=True, index=True)
    product_name: Mapped[str] = mapped_column(String(160))
    units_available: Mapped[int] = mapped_column(Integer)
    days_of_inventory: Mapped[float] = mapped_column(Float)
    stockout_risk: Mapped[str] = mapped_column(String(24))


class ShopifyDaily(Base):
    __tablename__ = "shopify_daily"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, unique=True, index=True)
    campaign_attributed_revenue: Mapped[float] = mapped_column(Float)
    platform_reported_revenue: Mapped[float] = mapped_column(Float)
    paid_revenue: Mapped[float] = mapped_column(Float)
    organic_revenue: Mapped[float] = mapped_column(Float)
    total_revenue: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


class ModelRun(Base):
    __tablename__ = "model_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_name: Mapped[str] = mapped_column(String(120))
    trained_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    train_rows: Mapped[int] = mapped_column(Integer)
    validation_rows: Mapped[int] = mapped_column(Integer)
    mae: Mapped[float] = mapped_column(Float)
    mape: Mapped[float] = mapped_column(Float)
    r2: Mapped[float] = mapped_column(Float)
    lower_residual: Mapped[float] = mapped_column(Float)
    upper_residual: Mapped[float] = mapped_column(Float)
    feature_summary: Mapped[str] = mapped_column(Text)


class Recommendation(Base):
    __tablename__ = "recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True)
    campaign_id: Mapped[str] = mapped_column(String(64), index=True)
    platform: Mapped[str] = mapped_column(String(24))
    campaign_name: Mapped[str] = mapped_column(String(160))
    audience_type: Mapped[str] = mapped_column(String(64))
    canonical_sku: Mapped[str] = mapped_column(String(96))
    current_budget: Mapped[float] = mapped_column(Float)
    proposed_budget: Mapped[float] = mapped_column(Float)
    budget_change: Mapped[float] = mapped_column(Float)
    current_roas: Mapped[float] = mapped_column(Float)
    projected_roas: Mapped[float] = mapped_column(Float)
    marginal_roas: Mapped[float] = mapped_column(Float)
    projected_revenue_change: Mapped[float] = mapped_column(Float)
    confidence: Mapped[str] = mapped_column(String(24))
    risk_flags: Mapped[str] = mapped_column(Text, default="[]")
    explanation: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24), default="PENDING")
    reviewer_comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class ExecutionLog(Base):
    __tablename__ = "execution_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recommendation_id: Mapped[int] = mapped_column(Integer, index=True)
    platform: Mapped[str] = mapped_column(String(24))
    campaign_id: Mapped[str] = mapped_column(String(64))
    payload: Mapped[str] = mapped_column(Text)
    execution_mode: Mapped[str] = mapped_column(String(32), default="STUBBED")
    status: Mapped[str] = mapped_column(String(32), default="READY")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
