"""Dashboard overview / stats schemas."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class OverviewStats(BaseModel):
    studies_total: int
    studies_completed: int
    studies_pending: int
    total_earnings: float
    currency: str = "GBP"
    active_sessions: int
    ai_tokens_used: int
    ai_cost_usd: float
    automation_success_rate: float  # 0..1
    automation_runs: int
    automation_failures: int
    recent_activity: list[dict[str, Any]] = []


class ActivityLogOut(BaseModel):
    id: str
    type: str
    message: str
    created_at: Any
