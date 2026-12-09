"""Research audit trail — append-only writes to research_audit_logs."""
from __future__ import annotations

from app.core.config import get_settings
from app.core.logging import get_logger

log = get_logger(__name__)


def audit(client, user_id: str, action: str, *, resource_type: str | None = None,  # noqa: ANN001
          resource_id: str | None = None, metadata: dict | None = None) -> None:
    """Write an audit entry. Never raises — audit failures are logged only."""
    if not get_settings().enable_audit_logs:
        return
    try:
        client.table("research_audit_logs").insert({
            "user_id": user_id,
            "action": action,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "metadata": metadata or {},
        }).execute()
    except Exception:  # noqa: BLE001 — auditing must not break the request
        log.warning("audit write failed for action=%s user=%s", action, user_id)
