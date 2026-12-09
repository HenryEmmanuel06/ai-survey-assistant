"""Automation jobs: enqueue, monitor via SSE, pause/resume/cancel, reports."""
from __future__ import annotations

import json
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request
from sse_starlette.sse import EventSourceResponse

from app.api.deps import ServiceDep, UserClientDep, UserDep
from app.automation.domain_guard import DomainGuard, load_db_domains
from app.automation.events import bus
from app.core.config import get_settings
from app.core.errors import ForbiddenDomainError, NotFoundError
from app.core.rate_limit import limiter
from app.schemas.automation import JobCreate, JobOut, LogOut
from app.services.db_helpers import get_row, list_rows
from app.workers.queue import enqueue_automation

router = APIRouter(prefix="/automation", tags=["automation"])


def _resolve_start_url(client, user_id: str, body: JobCreate) -> str:  # noqa: ANN001
    """Determine the URL the automation run will target."""
    if body.start_url:
        return body.start_url
    if body.mock_survey_id:
        survey = get_row(client, "mock_surveys", str(body.mock_survey_id), user_id)
        # Public take-page served by the Next.js frontend (mock environment only).
        return f"{get_settings().frontend_url.rstrip('/')}/mock-survey/{survey['id']}/take"
    raise HTTPException(422, "Provide either start_url or mock_survey_id")


@router.post("/jobs", response_model=JobOut, status_code=201)
@limiter.limit("10/minute")
async def create_job(request: Request, body: JobCreate, user: UserDep,
                     client: UserClientDep, service: ServiceDep) -> JobOut:
    start_url = _resolve_start_url(client, user.id, body)

    guard = DomainGuard(extra_domains=load_db_domains(service))
    try:
        guard.assert_allowed(start_url)
    except ForbiddenDomainError as exc:
        raise HTTPException(403, str(exc)) from exc

    test_profile = None
    if body.test_profile_id:
        test_profile = get_row(client, "test_profiles", str(body.test_profile_id), user.id)

    job = client.table("automation_jobs").insert({
        "user_id": user.id,
        "mock_survey_id": str(body.mock_survey_id) if body.mock_survey_id else None,
        "test_profile_id": str(body.test_profile_id) if body.test_profile_id else None,
        "status": "queued",
    }).execute().data[0]

    mode = enqueue_automation(job["id"], user.id, start_url, test_profile, body.use_ai_answers)
    return {**job, "status": "queued" if mode == "queued" else job["status"]}


@router.get("/jobs", response_model=list[JobOut])
def list_jobs(
    user: UserDep, client: UserClientDep,
    status: str | None = Query(default=None),
    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
) -> list[JobOut]:
    filters = {"status": status} if status else None
    return list_rows(client, "automation_jobs", user.id, limit, offset, filters=filters)


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: UUID, user: UserDep, client: UserClientDep) -> JobOut:
    return get_row(client, "automation_jobs", str(job_id), user.id)


@router.get("/jobs/{job_id}/logs", response_model=list[LogOut])
def job_logs(
    job_id: UUID, user: UserDep, client: UserClientDep,
    limit: int = Query(200, ge=1, le=1000),
) -> list[LogOut]:
    get_row(client, "automation_jobs", str(job_id), user.id)  # ownership check
    resp = (
        client.table("automation_logs").select("*")
        .eq("job_id", str(job_id)).eq("user_id", user.id)
        .order("created_at").limit(limit).execute()
    )
    return resp.data or []


@router.get("/jobs/{job_id}/events")
async def job_events(job_id: UUID, user: UserDep, client: UserClientDep) -> EventSourceResponse:
    """Server-Sent Events stream of live job updates."""
    job = get_row(client, "automation_jobs", str(job_id), user.id)

    async def gen():
        # Emit the snapshot first so the UI is consistent on reconnect.
        yield {"event": "snapshot", "data": json.dumps(job, default=str)}
        if job["status"] in ("completed", "failed", "cancelled"):
            return
        async for ev in bus.subscribe(str(job_id)):
            yield {"event": "update", "data": json.dumps(ev, default=str)}
            if ev.get("status") in ("completed", "failed", "cancelled"):
                return

    return EventSourceResponse(gen())


@router.post("/jobs/{job_id}/pause", response_model=JobOut)
def pause_job(job_id: UUID, user: UserDep, client: UserClientDep) -> JobOut:
    job = get_row(client, "automation_jobs", str(job_id), user.id)
    if job["status"] != "running":
        raise HTTPException(409, "job is not running")
    resp = client.table("automation_jobs").update({"status": "paused"}).eq("id", str(job_id)).execute()
    return resp.data[0]


@router.post("/jobs/{job_id}/resume", response_model=JobOut)
def resume_job(job_id: UUID, user: UserDep, client: UserClientDep) -> JobOut:
    job = get_row(client, "automation_jobs", str(job_id), user.id)
    if job["status"] != "paused":
        raise HTTPException(409, "job is not paused")
    resp = client.table("automation_jobs").update({"status": "running"}).eq("id", str(job_id)).execute()
    return resp.data[0]


@router.post("/jobs/{job_id}/cancel", response_model=JobOut)
def cancel_job(job_id: UUID, user: UserDep, client: UserClientDep) -> JobOut:
    job = get_row(client, "automation_jobs", str(job_id), user.id)
    if job["status"] not in ("queued", "running", "paused"):
        raise HTTPException(409, "job already finished")
    resp = (
        client.table("automation_jobs")
        .update({"status": "cancelled", "finished_at": "now()"})
        .eq("id", str(job_id)).execute()
    )
    return resp.data[0]


@router.get("/jobs/{job_id}/report")
def job_report(job_id: UUID, user: UserDep, client: UserClientDep) -> dict:
    job = get_row(client, "automation_jobs", str(job_id), user.id)
    if job["report"] is None:
        raise NotFoundError("report not available yet")
    return job["report"]
