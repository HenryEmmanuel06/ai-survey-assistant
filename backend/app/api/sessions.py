"""Browser session read endpoints (sessions are created by automation jobs)."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import UserClientDep, UserDep
from app.schemas.automation import SessionOut
from app.services.db_helpers import get_row, list_rows

router = APIRouter(prefix="/sessions", tags=["browser-sessions"])


@router.get("", response_model=list[SessionOut])
def list_sessions(
    user: UserDep, client: UserClientDep,
    status: str | None = Query(default=None),
    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
) -> list[SessionOut]:
    filters = {"status": status} if status else None
    return list_rows(client, "browser_sessions", user.id, limit, offset, order="started_at", filters=filters)


@router.get("/{session_id}", response_model=SessionOut)
def get_session(session_id: UUID, user: UserDep, client: UserClientDep) -> SessionOut:
    return get_row(client, "browser_sessions", str(session_id), user.id)


@router.post("/{session_id}/terminate", response_model=SessionOut)
def terminate_session(session_id: UUID, user: UserDep, client: UserClientDep) -> SessionOut:
    """Mark a session terminated; the worker polls job/session status to stop."""
    row = get_row(client, "browser_sessions", str(session_id), user.id)
    if row["status"] not in ("active", "starting", "paused"):
        raise HTTPException(409, "session is not running")
    resp = (
        client.table("browser_sessions")
        .update({"status": "terminated", "ended_at": "now()"})
        .eq("id", str(session_id)).eq("user_id", user.id)
        .execute()
    )
    return resp.data[0]
