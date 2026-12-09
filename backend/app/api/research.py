"""Research automation API: accounts, scope, discovery, sessions, results, analytics.

Credentials are accepted over /connect, encrypted server-side via Fernet, and
never echoed back. All scope/origin/study checks fail closed.
"""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from sse_starlette.sse import EventSourceResponse

from app.api.deps import ServiceDep, UserClientDep, UserDep
from app.automation.events import bus
from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.research.audit import audit
from app.research.crypto import encrypt_credentials
from app.research.scope import check_origin_allowed, check_study_approved, require_research_ready
from app.schemas.research import (
    AccountConnectRequest,
    ApprovedStudyCreate,
    ApprovedStudyOut,
    ApprovedStudyUpdate,
    AuditLogOut,
    AuthorizationCreate,
    AuthorizationOut,
    BrowserEventOut,
    BrowserStateOut,
    DiscoverRunOut,
    DiscoveryIn,
    DiscoveryOut,
    QuestionTestResultOut,
    ResearchAccountCreate,
    ResearchAccountOut,
    ResearchAccountUpdate,
    ResearchAnalytics,
    ResearchSessionCreate,
    ResearchSessionOut,
    SkippedSurveyOut,
    SurveyFiltersOut,
    SurveyFiltersUpdate,
    SurveyTestResultOut,
    SyntheticProfileCreate,
    SyntheticProfileOut,
    SyntheticProfileUpdate,
)
from app.services.db_helpers import delete_row, get_row, insert_row, list_rows, update_row
from app.workers.queue import enqueue_research_session

router = APIRouter(prefix="/research", tags=["research"])

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_filters(client, user_id: str) -> dict:  # noqa: ANN001
    resp = client.table("survey_filters").select("*").eq("user_id", user_id).maybe_single().execute()
    if resp.data:
        return resp.data
    return insert_row(client, "survey_filters", {"user_id": user_id})


def _approved_ids(client, user_id: str) -> list[str]:  # noqa: ANN001
    rows = client.table("approved_studies").select("study_identifier") \
        .eq("user_id", user_id).eq("enabled", True).execute().data or []
    return [r["study_identifier"] for r in rows]


# ---------------------------------------------------------------------------
# Research accounts
# ---------------------------------------------------------------------------

@router.get("/accounts", response_model=list[ResearchAccountOut])
def list_accounts(user: UserDep, client: UserClientDep) -> list[ResearchAccountOut]:
    return list_rows(client, "research_accounts", user.id)


@router.post("/accounts", response_model=ResearchAccountOut, status_code=201)
def create_account(body: ResearchAccountCreate, user: UserDep, client: UserClientDep) -> ResearchAccountOut:
    if body.base_url:
        check_origin_allowed(body.base_url)  # env allowlist still applies
    row = insert_row(client, "research_accounts", {
        "user_id": user.id, "label": body.label,
        "environment": body.environment, "base_url": body.base_url,
    })
    audit(client, user.id, "account.create", resource_type="research_account", resource_id=row["id"])
    return row


@router.get("/accounts/{account_id}", response_model=ResearchAccountOut)
def get_account(account_id: UUID, user: UserDep, client: UserClientDep) -> ResearchAccountOut:
    return get_row(client, "research_accounts", str(account_id), user.id)


@router.patch("/accounts/{account_id}", response_model=ResearchAccountOut)
def update_account(account_id: UUID, body: ResearchAccountUpdate, user: UserDep,
                   client: UserClientDep) -> ResearchAccountOut:
    if body.base_url:
        check_origin_allowed(body.base_url)
    return update_row(client, "research_accounts", str(account_id), user.id,
                      body.model_dump(exclude_unset=True))


@router.delete("/accounts/{account_id}", status_code=204, response_model=None)
def delete_account(account_id: UUID, user: UserDep, client: UserClientDep) -> None:
    delete_row(client, "research_accounts", str(account_id), user.id)
    audit(client, user.id, "account.delete", resource_type="research_account",
          resource_id=str(account_id))


@router.post("/accounts/{account_id}/connect", response_model=ResearchAccountOut)
@limiter.limit("10/minute")
def connect_account(request: Request, account_id: UUID, body: AccountConnectRequest,
                    user: UserDep, client: UserClientDep) -> ResearchAccountOut:
    """Store encrypted session credentials and mark the account connected.

    NOTE: there is no public Prolific participant/test-account API. For the
    sanctioned sandbox connector the token is an opaque environment-issued
    credential; with the internal simulator connector any non-empty token is
    accepted. See docs/DEPLOYMENT.md for the documented blocker.
    """
    account = get_row(client, "research_accounts", str(account_id), user.id)
    if account.get("base_url"):
        check_origin_allowed(account["base_url"])

    expires = datetime.now(timezone.utc) + timedelta(seconds=body.expires_in_seconds)
    ciphertext = encrypt_credentials({"token": body.token, "environment": account["environment"]})
    row = update_row(client, "research_accounts", str(account_id), user.id, {
        "status": "connected",
        "credentials_encrypted": ciphertext,
        "session_expires_at": expires.isoformat(),
        "connected_at": datetime.now(timezone.utc).isoformat(),
        "last_error": None,
    })
    audit(client, user.id, "account.connect", resource_type="research_account",
          resource_id=str(account_id), metadata={"environment": account["environment"]})
    return row


@router.post("/accounts/{account_id}/disconnect", response_model=ResearchAccountOut)
def disconnect_account(account_id: UUID, user: UserDep, client: UserClientDep) -> ResearchAccountOut:
    get_row(client, "research_accounts", str(account_id), user.id)
    row = update_row(client, "research_accounts", str(account_id), user.id, {
        "status": "disconnected", "credentials_encrypted": None, "session_expires_at": None,
    })
    audit(client, user.id, "account.disconnect", resource_type="research_account",
          resource_id=str(account_id))
    return row


@router.post("/accounts/{account_id}/reauth", response_model=ResearchAccountOut)
@limiter.limit("10/minute")
def reauth_account(request: Request, account_id: UUID, body: AccountConnectRequest,
                   user: UserDep, client: UserClientDep) -> ResearchAccountOut:
    """Reauthenticate an expired session — same flow as connect."""
    account = get_row(client, "research_accounts", str(account_id), user.id)
    audit(client, user.id, "account.reauth", resource_type="research_account",
          resource_id=str(account_id), metadata={"previous_status": account["status"]})
    return connect_account(request, account_id, body, user, client)


# ---------------------------------------------------------------------------
# Authorizations (scope records)
# ---------------------------------------------------------------------------

@router.get("/accounts/{account_id}/authorizations", response_model=list[AuthorizationOut])
def list_authorizations(account_id: UUID, user: UserDep, client: UserClientDep) -> list[AuthorizationOut]:
    get_row(client, "research_accounts", str(account_id), user.id)
    resp = client.table("research_authorizations").select("*") \
        .eq("account_id", str(account_id)).eq("user_id", user.id) \
        .order("granted_at", desc=True).execute()
    return resp.data or []


@router.post("/accounts/{account_id}/authorizations", response_model=AuthorizationOut, status_code=201)
def create_authorization(account_id: UUID, body: AuthorizationCreate, user: UserDep,
                         client: UserClientDep) -> AuthorizationOut:
    get_row(client, "research_accounts", str(account_id), user.id)
    row = insert_row(client, "research_authorizations", {
        "account_id": str(account_id), "user_id": user.id,
        "reference": body.reference, "scope_description": body.scope_description,
        "allowed_origins": body.allowed_origins,
        "approved_study_ids": body.approved_study_ids,
        "expires_at": body.expires_at.isoformat() if body.expires_at else None,
    })
    audit(client, user.id, "authorization.record", resource_type="research_authorization",
          resource_id=row["id"], metadata={"reference": body.reference})
    return row


# ---------------------------------------------------------------------------
# Approved studies
# ---------------------------------------------------------------------------

@router.get("/studies", response_model=list[ApprovedStudyOut])
def list_approved_studies(user: UserDep, client: UserClientDep) -> list[ApprovedStudyOut]:
    return list_rows(client, "approved_studies", user.id)


@router.post("/studies", response_model=ApprovedStudyOut, status_code=201)
def add_approved_study(body: ApprovedStudyCreate, user: UserDep, client: UserClientDep) -> ApprovedStudyOut:
    if body.account_id:
        get_row(client, "research_accounts", str(body.account_id), user.id)
    row = insert_row(client, "approved_studies", {
        "user_id": user.id, "account_id": str(body.account_id) if body.account_id else None,
        "study_identifier": body.study_identifier, "name": body.name,
        "enabled": body.enabled, "notes": body.notes,
    })
    audit(client, user.id, "study.approve", resource_type="approved_study",
          resource_id=row["id"], metadata={"study": body.study_identifier})
    return row


@router.patch("/studies/{study_id}", response_model=ApprovedStudyOut)
def update_approved_study(study_id: UUID, body: ApprovedStudyUpdate, user: UserDep,
                          client: UserClientDep) -> ApprovedStudyOut:
    return update_row(client, "approved_studies", str(study_id), user.id,
                      body.model_dump(exclude_unset=True))


@router.delete("/studies/{study_id}", status_code=204, response_model=None)
def remove_approved_study(study_id: UUID, user: UserDep, client: UserClientDep) -> None:
    delete_row(client, "approved_studies", str(study_id), user.id)


# ---------------------------------------------------------------------------
# Survey filters
# ---------------------------------------------------------------------------

@router.get("/filters", response_model=SurveyFiltersOut)
def get_filters(user: UserDep, client: UserClientDep) -> SurveyFiltersOut:
    return _get_filters(client, user.id)


@router.put("/filters", response_model=SurveyFiltersOut)
def put_filters(body: SurveyFiltersUpdate, user: UserDep, client: UserClientDep) -> SurveyFiltersOut:
    existing = _get_filters(client, user.id)
    row = update_row(client, "survey_filters", existing["id"], user.id,
                     body.model_dump(exclude_unset=True))
    audit(client, user.id, "filters.update", resource_type="survey_filters",
          resource_id=row["id"], metadata=body.model_dump(exclude_unset=True))
    return row


# ---------------------------------------------------------------------------
# Synthetic profiles
# ---------------------------------------------------------------------------

@router.get("/profiles", response_model=list[SyntheticProfileOut])
def list_synthetic(user: UserDep, client: UserClientDep) -> list[SyntheticProfileOut]:
    return list_rows(client, "synthetic_profiles", user.id)


@router.post("/profiles", response_model=SyntheticProfileOut, status_code=201)
def create_synthetic(body: SyntheticProfileCreate, user: UserDep, client: UserClientDep) -> SyntheticProfileOut:
    return insert_row(client, "synthetic_profiles", {"user_id": user.id, **body.model_dump()})


@router.patch("/profiles/{profile_id}", response_model=SyntheticProfileOut)
def update_synthetic(profile_id: UUID, body: SyntheticProfileUpdate, user: UserDep,
                     client: UserClientDep) -> SyntheticProfileOut:
    return update_row(client, "synthetic_profiles", str(profile_id), user.id,
                      body.model_dump(exclude_unset=True))


@router.delete("/profiles/{profile_id}", status_code=204, response_model=None)
def delete_synthetic(profile_id: UUID, user: UserDep, client: UserClientDep) -> None:
    delete_row(client, "synthetic_profiles", str(profile_id), user.id)


# ---------------------------------------------------------------------------
# Survey discovery
# ---------------------------------------------------------------------------

@router.get("/discoveries", response_model=list[DiscoveryOut])
def list_discoveries(user: UserDep, client: UserClientDep,
                     limit: int = Query(100, ge=1, le=500)) -> list[DiscoveryOut]:
    return list_rows(client, "survey_discoveries", user.id, limit=limit)


@router.post("/discoveries/seed", response_model=DiscoveryOut, status_code=201)
def seed_discovery(body: DiscoveryIn, user: UserDep, client: UserClientDep) -> DiscoveryOut:
    """Manually register a discovered survey (used by the simulator connector)."""
    check_origin_allowed(body.url)
    check_study_approved(body.external_id, _approved_ids(client, user.id))
    return insert_row(client, "survey_discoveries", {
        "user_id": user.id, **body.model_dump(),
    })


@router.post("/discover", response_model=DiscoverRunOut)
@limiter.limit("5/minute")
def run_discovery(request: Request, user: UserDep, client: UserClientDep, service: ServiceDep) -> DiscoverRunOut:
    """Run survey discovery against the configured environment.

    If RESEARCH_BASE_URL is unset, falls back to the internal mock-survey
    simulator and registers each user-owned mock survey as a discovery —
    the documented development path while no public participant API exists.
    """
    from app.research.discovery import discover_surveys
    result = discover_surveys(client, user.id)
    audit(client, user.id, "discovery.run", metadata=result)
    return DiscoverRunOut(**result)


# ---------------------------------------------------------------------------
# Automation sessions
# ---------------------------------------------------------------------------

@router.post("/sessions", response_model=ResearchSessionOut, status_code=201)
@limiter.limit("10/minute")
def start_session(request: Request, body: ResearchSessionCreate, user: UserDep,
                  client: UserClientDep, service: ServiceDep) -> ResearchSessionOut:
    require_research_ready()
    account = get_row(client, "research_accounts", str(body.account_id), user.id)
    if account["status"] != "connected":
        raise HTTPException(409, "Research account is not connected")
    expires = account.get("session_expires_at")
    if expires and datetime.fromisoformat(expires) < datetime.now(timezone.utc):
        update_row(client, "research_accounts", str(account["id"]), user.id, {"status": "expired"})
        raise HTTPException(409, "Research session expired — reauthenticate the account")
    if body.mode == "autonomous" and get_settings().require_human_review:
        mode = "manual_review"
    else:
        mode = body.mode
    if body.synthetic_profile_id:
        get_row(client, "synthetic_profiles", str(body.synthetic_profile_id), user.id)

    # Daily session cap from the user's filter config.
    filt = _get_filters(client, user.id)
    today = datetime.now(timezone.utc).date().isoformat()
    todays = client.table("automation_sessions").select("id") \
        .eq("user_id", user.id).gte("created_at", today).execute().data or []
    if len(todays) >= filt.get("max_sessions_per_day", 10):
        raise HTTPException(429, "Daily testing session limit reached")

    row = insert_row(client, "automation_sessions", {
        "user_id": user.id, "account_id": str(body.account_id),
        "synthetic_profile_id": str(body.synthetic_profile_id) if body.synthetic_profile_id else None,
        "mode": mode, "status": "queued",
    })
    enqueue_research_session(str(row["id"]), user.id)
    audit(client, user.id, "session.start", resource_type="automation_session",
          resource_id=row["id"], metadata={"mode": mode})
    return row


@router.get("/sessions", response_model=list[ResearchSessionOut])
def list_sessions(user: UserDep, client: UserClientDep) -> list[ResearchSessionOut]:
    return list_rows(client, "automation_sessions", user.id)


@router.get("/sessions/{session_id}", response_model=ResearchSessionOut)
def get_session(session_id: UUID, user: UserDep, client: UserClientDep) -> ResearchSessionOut:
    return get_row(client, "automation_sessions", str(session_id), user.id)


def _set_status(client, session_id: str, user_id: str, status: str, extra: dict | None = None) -> dict:  # noqa: ANN001
    payload = {"status": status, **(extra or {})}
    if status in ("stopped", "emergency_stopped", "completed", "failed"):
        payload["ended_at"] = datetime.now(timezone.utc).isoformat()
    return update_row(client, "automation_sessions", session_id, user_id, payload)


@router.post("/sessions/{session_id}/pause", response_model=ResearchSessionOut)
def pause_session(session_id: UUID, user: UserDep, client: UserClientDep) -> ResearchSessionOut:
    s = get_row(client, "automation_sessions", str(session_id), user.id)
    if s["status"] != "running":
        raise HTTPException(409, "Session is not running")
    audit(client, user.id, "session.pause", resource_type="automation_session", resource_id=str(session_id))
    return _set_status(client, str(session_id), user.id, "paused")


@router.post("/sessions/{session_id}/resume", response_model=ResearchSessionOut)
def resume_session(session_id: UUID, user: UserDep, client: UserClientDep) -> ResearchSessionOut:
    s = get_row(client, "automation_sessions", str(session_id), user.id)
    if s["status"] != "paused":
        raise HTTPException(409, "Session is not paused")
    audit(client, user.id, "session.resume", resource_type="automation_session", resource_id=str(session_id))
    return _set_status(client, str(session_id), user.id, "running")


@router.post("/sessions/{session_id}/stop", response_model=ResearchSessionOut)
def stop_session(session_id: UUID, user: UserDep, client: UserClientDep) -> ResearchSessionOut:
    s = get_row(client, "automation_sessions", str(session_id), user.id)
    if s["status"] not in ("queued", "running", "paused"):
        raise HTTPException(409, "Session already finished")
    audit(client, user.id, "session.stop", resource_type="automation_session", resource_id=str(session_id))
    return _set_status(client, str(session_id), user.id, "stopped")


@router.post("/sessions/{session_id}/emergency-stop", response_model=ResearchSessionOut)
def emergency_stop(session_id: UUID, user: UserDep, client: UserClientDep) -> ResearchSessionOut:
    if not get_settings().emergency_stop_enabled:
        raise HTTPException(403, "Emergency stop disabled (EMERGENCY_STOP_ENABLED=false)")
    s = get_row(client, "automation_sessions", str(session_id), user.id)
    if s["status"] not in ("queued", "running", "paused"):
        raise HTTPException(409, "Session already finished")
    audit(client, user.id, "session.emergency_stop", resource_type="automation_session",
          resource_id=str(session_id))
    return _set_status(client, str(session_id), user.id, "emergency_stopped",
                       {"emergency_stop": True})


@router.get("/sessions/{session_id}/events")
async def session_events(session_id: UUID, user: UserDep, client: UserClientDep):
    """SSE stream of live session updates (research channel)."""
    get_row(client, "automation_sessions", str(session_id), user.id)
    sid = str(session_id)

    async def gen():
        q = await bus.subscribe(f"research-session:{sid}")
        try:
            yield {"event": "snapshot", "data": json.dumps(
                get_row(client, "automation_sessions", sid, user.id), default=str)}
            while True:
                yield {"event": "update", "data": await q.get()}
        finally:
            await bus.unsubscribe(f"research-session:{sid}", q)

    return EventSourceResponse(gen())


@router.get("/sessions/{session_id}/browser", response_model=BrowserStateOut)
def browser_state(session_id: UUID, user: UserDep, client: UserClientDep) -> BrowserStateOut:
    s = get_row(client, "automation_sessions", str(session_id), user.id)
    events = (client.table("browser_events").select("url,event_type,action,message,screenshot_path,created_at")
              .eq("session_id", str(session_id)).order("created_at", desc=True).limit(50)
              .execute().data or [])
    nav = [e["url"] for e in events if e.get("event_type") == "navigation" and e.get("url")]
    shot = next((e["screenshot_path"] for e in events
                 if e.get("event_type") == "screenshot" and e.get("screenshot_path")), None)
    return BrowserStateOut(
        session_id=session_id, status=s["status"], current_url=s.get("current_url"),
        current_survey_id=s.get("current_survey_id"), current_question=s.get("current_question"),
        last_screenshot=shot, navigation_history=list(reversed(nav)), recent_events=events,
    )


@router.get("/sessions/{session_id}/browser-events", response_model=list[BrowserEventOut])
def list_browser_events(session_id: UUID, user: UserDep, client: UserClientDep) -> list[BrowserEventOut]:
    get_row(client, "automation_sessions", str(session_id), user.id)
    return (client.table("browser_events").select("*")
            .eq("session_id", str(session_id)).order("created_at").limit(500).execute().data or [])


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------

@router.get("/results", response_model=list[SurveyTestResultOut])
def list_results(user: UserDep, client: UserClientDep,
                 session_id: UUID | None = Query(None)) -> list[SurveyTestResultOut]:
    q = client.table("survey_test_results").select("*").eq("user_id", user.id) \
        .order("created_at", desc=True).limit(200)
    if session_id:
        q = q.eq("session_id", str(session_id))
    return q.execute().data or []


@router.get("/results/{result_id}/questions", response_model=list[QuestionTestResultOut])
def result_questions(result_id: UUID, user: UserDep, client: UserClientDep) -> list[QuestionTestResultOut]:
    get_row(client, "survey_test_results", str(result_id), user.id)
    return (client.table("question_test_results").select("*")
            .eq("survey_test_result_id", str(result_id)).order("created_at").execute().data or [])


@router.get("/skipped", response_model=list[SkippedSurveyOut])
def list_skipped(user: UserDep, client: UserClientDep,
                 session_id: UUID | None = Query(None)) -> list[SkippedSurveyOut]:
    q = client.table("skipped_surveys").select("*").eq("user_id", user.id) \
        .order("created_at", desc=True).limit(200)
    if session_id:
        q = q.eq("session_id", str(session_id))
    return q.execute().data or []


# ---------------------------------------------------------------------------
# Analytics + export
# ---------------------------------------------------------------------------

def _analytics(client, user_id: str) -> ResearchAnalytics:  # noqa: ANN001
    discoveries = client.table("survey_discoveries").select("id,eligibility") \
        .eq("user_id", user_id).execute().data or []
    results = client.table("survey_test_results").select("status,duration_seconds,validation_report") \
        .eq("user_id", user_id).execute().data or []
    skipped = client.table("skipped_surveys").select("reason") \
        .eq("user_id", user_id).execute().data or []
    questions = client.table("question_test_results").select("confidence,validation_status") \
        .eq("user_id", user.id).execute().data or []
    sessions = client.table("automation_sessions").select("ai_tokens_used,ai_cost_usd,human_interventions") \
        .eq("user_id", user.id).execute().data or []

    durations = [r["duration_seconds"] for r in results if r.get("duration_seconds")]
    skip_reasons: dict[str, int] = {}
    for s in skipped:
        skip_reasons[s["reason"]] = skip_reasons.get(s["reason"], 0) + 1

    with_conf = [q for q in questions if q.get("confidence") is not None]
    high_conf = [q for q in with_conf if q["confidence"] >= 0.8]
    validated = [q for q in questions if q["validation_status"] in ("validated", "validation_failed")]
    val_ok = [q for q in validated if q["validation_status"] == "validated"]

    return ResearchAnalytics(
        surveys_discovered=len(discoveries),
        surveys_eligible=sum(1 for d in discoveries if d["eligibility"] == "eligible"),
        surveys_completed=sum(1 for r in results if r["status"] == "completed"),
        surveys_failed=sum(1 for r in results if r["status"] == "failed"),
        surveys_skipped=len(skipped),
        skip_reasons=skip_reasons,
        avg_completion_seconds=round(sum(durations) / len(durations), 2) if durations else 0.0,
        question_classification_accuracy=round(len(high_conf) / len(with_conf), 3) if with_conf else 0.0,
        response_validation_accuracy=round(len(val_ok) / len(validated), 3) if validated else 0.0,
        ai_tokens_used=sum(s.get("ai_tokens_used", 0) for s in sessions),
        ai_cost_usd=round(sum(float(s.get("ai_cost_usd") or 0) for s in sessions), 6),
        human_interventions=sum(s.get("human_interventions", 0) for s in sessions),
    )


@router.get("/analytics", response_model=ResearchAnalytics)
def analytics(user: UserDep, client: UserClientDep) -> ResearchAnalytics:
    return _analytics(client, user.id)


@router.get("/analytics/export")
def export_analytics(user: UserDep, client: UserClientDep,
                     format: Literal["csv", "json"] = Query("json")):  # noqa: F821
    """Export research results as CSV or JSON."""
    results = client.table("survey_test_results").select(
        "id,session_id,status,duration_seconds,answers,validation_report,started_at,finished_at"
    ).eq("user_id", user.id).order("created_at", desc=True).execute().data or []
    audit(client, user.id, "analytics.export", metadata={"format": format})

    if format == "json":
        return {"generated_at": datetime.now(timezone.utc).isoformat(),
                "analytics": _analytics(client, user.id).model_dump(),
                "results": results}

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["result_id", "session_id", "status", "duration_seconds",
                "started_at", "finished_at", "synthetic_answers"])
    for r in results:
        w.writerow([r["id"], r["session_id"], r["status"], r.get("duration_seconds"),
                    r.get("started_at"), r.get("finished_at"), json.dumps(r.get("answers", {}))])
    return PlainTextResponse(buf.getvalue(), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=research-results.csv"})


# ---------------------------------------------------------------------------
# Audit trail
# ---------------------------------------------------------------------------

@router.get("/audit", response_model=list[AuditLogOut])
def list_audit(user: UserDep, client: UserClientDep,
               limit: int = Query(200, ge=1, le=1000)) -> list[AuditLogOut]:
    return (client.table("research_audit_logs").select("*")
            .eq("user_id", user.id).order("created_at", desc=True).limit(limit)
            .execute().data or [])
