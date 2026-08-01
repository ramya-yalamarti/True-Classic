from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class OptimizerRequest(BaseModel):
    target_roas: float = Field(4.0, ge=1.0, le=20.0)
    max_nc_cpa: float = Field(55.0, ge=1.0, le=500.0)
    max_change_pct: float = Field(0.25, ge=0.05, le=0.60)
    min_prospecting_share: float = Field(0.35, ge=0.10, le=0.80)
    increment: float = Field(100.0, ge=25.0, le=1000.0)


class ReviewRequest(BaseModel):
    comment: Optional[str] = None
    adjusted_budget: Optional[float] = Field(None, ge=0.0)


class AIBriefRequest(BaseModel):
    recommendation_id: int
