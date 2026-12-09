"""Redis-backed job queue (RQ). Falls back to inline execution without Redis."""
from __future__ import annotations

import redis
from rq import Queue

from app.core.config import get_settings
from app.core.logging import get_logger

log = get_logger(__name__)

_queue: Queue | None = None
_redis_ok: bool | None = None


def get_queue() -> Queue | None:
    """Return the RQ queue, or None if Redis is unreachable."""
    global _queue, _redis_ok
    if _redis_ok is False:
        return None
    if _queue is not None:
        return _queue
    try:
        conn = redis.from_url(get_settings().redis_url, socket_connect_timeout=2)
        conn.ping()
        _queue = Queue("automation", connection=conn, default_timeout=600)
        _redis_ok = True
        return _queue
    except Exception as exc:
        log.warning("redis unavailable (%s); jobs will run inline", exc)
        _redis_ok = False
        return None


def enqueue_automation(job_id: str, user_id: str, start_url: str,
                       test_profile: dict | None, use_ai: bool) -> str:
    """Enqueue an automation run. Returns 'queued' or 'inline'."""
    from app.automation.runner import run_automation_job_sync

    q = get_queue()
    if q is not None:
        q.enqueue(
            run_automation_job_sync,
            job_id, user_id, start_url, test_profile, use_ai,
            job_id=f"automation-{job_id}",
        )
        return "queued"

    # No Redis — run synchronously in a background thread so the API stays responsive.
    import threading
    threading.Thread(
        target=run_automation_job_sync,
        args=(job_id, user_id, start_url, test_profile, use_ai),
        daemon=True,
    ).start()
    return "inline"


def enqueue_research_session(session_id: str, user_id: str) -> str:
    """Enqueue a research automation session. Returns 'queued' or 'inline'.

    Worker deduplication: if a session row was already picked up (status not
    'queued'), the runner exits immediately — safe recovery after restarts
    without duplicating test submissions.
    """
    from app.research.runner import run_research_session_sync

    q = get_queue()
    if q is not None:
        q.enqueue(
            run_research_session_sync,
            session_id, user_id,
            job_id=f"research-{session_id}",
        )
        return "queued"

    import threading
    threading.Thread(
        target=run_research_session_sync,
        args=(session_id, user_id),
        daemon=True,
    ).start()
    return "inline"
