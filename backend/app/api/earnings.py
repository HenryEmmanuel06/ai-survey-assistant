"""Earnings CRUD and analytics."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Query

from app.api.deps import UserClientDep, UserDep
from app.schemas.studies import (
    EarningCreate,
    EarningOut,
    EarningsPeriodTotal,
    EarningsSummary,
    EarningUpdate,
)
from app.services.db_helpers import delete_row, get_row, insert_row, list_rows, update_row

router = APIRouter(prefix="/earnings", tags=["earnings"])


@router.get("", response_model=list[EarningOut])
def list_earnings(
    user: UserDep, client: UserClientDep,
    limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0),
) -> list[EarningOut]:
    return list_rows(client, "earnings", user.id, limit, offset, order="earned_at")


@router.post("", response_model=EarningOut, status_code=201)
def create_earning(body: EarningCreate, user: UserDep, client: UserClientDep) -> EarningOut:
    data = body.model_dump()
    data["user_id"] = user.id
    if data.get("study_id"):
        data["study_id"] = str(data["study_id"])
    data["earned_at"] = (data.get("earned_at") or datetime.now(timezone.utc)).isoformat()
    return insert_row(client, "earnings", data)


@router.get("/summary", response_model=EarningsSummary)
def earnings_summary(user: UserDep, client: UserClientDep) -> EarningsSummary:
    rows = client.table("earnings").select("amount,currency,earned_at").eq("user_id", user.id).execute().data or []

    def bucket(rows, key_fn):
        agg: dict[str, tuple[float, int]] = defaultdict(lambda: (0.0, 0))
        for r in rows:
            ts = datetime.fromisoformat(str(r["earned_at"]).replace("Z", "+00:00"))
            k = key_fn(ts)
            total, cnt = agg[k]
            agg[k] = (total + float(r["amount"]), cnt + 1)
        return [EarningsPeriodTotal(period=k, total=t, count=c) for k, (t, c) in sorted(agg.items())]

    daily = bucket(rows, lambda t: t.strftime("%Y-%m-%d"))
    weekly = bucket(rows, lambda t: f"{t.isocalendar().year}-W{t.isocalendar().week:02d}")
    monthly = bucket(rows, lambda t: t.strftime("%Y-%m"))
    currency = rows[0]["currency"] if rows else "GBP"
    return EarningsSummary(
        daily=daily, weekly=weekly, monthly=monthly,
        total_earned=sum(float(r["amount"]) for r in rows), currency=currency,
    )


@router.get("/{earning_id}", response_model=EarningOut)
def get_earning(earning_id: UUID, user: UserDep, client: UserClientDep) -> EarningOut:
    return get_row(client, "earnings", str(earning_id), user.id)


@router.patch("/{earning_id}", response_model=EarningOut)
def update_earning(earning_id: UUID, body: EarningUpdate, user: UserDep, client: UserClientDep) -> EarningOut:
    data = body.model_dump(exclude_unset=True)
    if data.get("earned_at"):
        data["earned_at"] = data["earned_at"].isoformat()
    return update_row(client, "earnings", str(earning_id), user.id, data)


@router.delete("/{earning_id}", status_code=204, response_model=None)
def delete_earning(earning_id: UUID, user: UserDep, client: UserClientDep) -> None:
    delete_row(client, "earnings", str(earning_id), user.id)
