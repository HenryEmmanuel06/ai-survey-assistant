"""Health endpoints (unversioned /health + versioned ping)."""
from __future__ import annotations

from fastapi import APIRouter

from app import __version__
from app.core.config import get_settings
from app.schemas.common import HealthResponse
from app.workers.queue import get_queue

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    s = get_settings()
    return HealthResponse(status="ok", version=__version__, environment=s.app_env)


@router.get("/health/ready")
def readiness() -> dict:
    """Readiness: Redis connectivity (DB reachability is validated by Supabase client)."""
    return {"status": "ok", "redis": get_queue() is not None}
