"""Dashboard overview stats and activity log aggregation."""
from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.deps import UserClientDep, UserDep
from app.schemas.stats import ActivityLogOut, OverviewStats
from app.services.db_helpers import count_rows, list_rows, sum_column

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("/overview", response_model=OverviewStats)
def overview(user: UserDep, client: UserClientDep) -> OverviewStats:
    studies_total = count_rows(client, "studies", user.id)
    studies_completed = count_rows(client, "studies", user.id, {"status": "completed"})
    studies_pending = count_rows(client, "studies", user.id, {"status": "pending"})
    total_earnings = sum_column(client, "earnings", user.id, "amount")

    active_sessions = 0
    for st in ("starting", "active", "paused"):
        active_sessions += count_rows(client, "browser_sessions", user.id, {"status": st})

    ai_rows = client.table("ai_usage_logs").select("total_tokens,cost_usd").eq("user_id", user.id).execute().data or []
    ai_tokens = sum(r["total_tokens"] for r in ai_rows)
    ai_cost = sum(float(r["cost_usd"]) for r in ai_rows)

    jobs = client.table("automation_jobs").select("status").eq("user_id", user.id).execute().data or []
    runs = len(jobs)
    failures = sum(1 for j in jobs if j["status"] == "failed")
    successes = sum(1 for j in jobs if j["status"] == "completed")
    success_rate = (successes / runs) if runs else 0.0

    # Recent activity: latest automation logs + completed studies
    logs = list_rows(client, "automation_logs", user.id, limit=8)
    activity = [
        {"id": l["id"], "type": l["event_type"], "message": l["message"], "created_at": l["created_at"]}
        for l in logs
    ]

    return OverviewStats(
        studies_total=studies_total,
        studies_completed=studies_completed,
        studies_pending=studies_pending,
        total_earnings=total_earnings,
        active_sessions=active_sessions,
        ai_tokens_used=ai_tokens,
        ai_cost_usd=round(ai_cost, 6),
        automation_success_rate=round(success_rate, 3),
        automation_runs=runs,
        automation_failures=failures,
        recent_activity=activity,
    )


@router.get("/activity", response_model=list[ActivityLogOut])
def activity(user: UserDep, client: UserClientDep,
             limit: int = Query(100, ge=1, le=500)) -> list[ActivityLogOut]:
    logs = list_rows(client, "automation_logs", user.id, limit=limit)
    return [
        ActivityLogOut(id=l["id"], type=l["event_type"], message=l["message"], created_at=l["created_at"])
        for l in logs
    ]
