"""Survey discovery — delegates source selection to the connector registry.

`app.research.connectors` owns the platform contract (authenticate ->
list_studies); this module owns persistence: upserting results into
`survey_discoveries` and enforcing the hard origin guards on every URL.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException

from app.core.config import get_settings
from app.core.logging import get_logger
from app.research.connectors import (
    ConnectorError,
    EnvironmentConnector,
    SimulatorConnector,
    get_connector,
)
from app.research.scope import (
    assert_localhost_only,
    assert_not_blocked_platform,
    is_blocked_platform,
    is_loopback,
)

log = get_logger(__name__)


def _upsert_discovery(client, user_id: str, d: dict) -> str:  # noqa: ANN001
    """Insert-or-update a discovery keyed on (user_id, external_id)."""
    existing = (
        client.table("survey_discoveries").select("id")
        .eq("user_id", user_id).eq("external_id", d["external_id"])
        .maybe_single().execute()
    )
    if existing.data:
        client.table("survey_discoveries").update(d).eq("id", existing.data["id"]).execute()
        return "updated"
    client.table("survey_discoveries").insert({"user_id": user_id, **d}).execute()
    return "discovered"


def discover_surveys(client, user_id: str) -> dict:  # noqa: ANN001
    """Discover surveys; returns {'discovered', 'updated', 'source'}."""
    s = get_settings()
    try:
        connector = get_connector(client=client, user_id=user_id, settings=s)
    except ConnectorError as exc:
        raise HTTPException(403, str(exc)) from exc

    if isinstance(connector, EnvironmentConnector):
        # Guard the connector endpoint itself before any outbound request.
        assert_not_blocked_platform(connector.base_url)
        assert_localhost_only(connector.base_url, s)
        found = connector.list_studies()
        if found is None:
            # Environment unavailable → fall back to the internal simulator.
            connector = SimulatorConnector(client, user_id, s.frontend_url)
            found = connector.list_studies()
    else:
        found = connector.list_studies() if connector else []

    discovered = updated = 0
    now = datetime.now(timezone.utc).isoformat()
    for d in found or []:
        # Drop discovered surveys whose URLs violate the hard guards.
        url = d.get("url") or ""
        if is_blocked_platform(url) or (s.research_localhost_only and not is_loopback(url)):
            log.warning("discovery dropped by platform guard: %s", url)
            continue
        d.setdefault("discovered_at", now)
        if _upsert_discovery(client, user_id, d) == "discovered":
            discovered += 1
        else:
            updated += 1
    return {"discovered": discovered, "updated": updated,
            "source": connector.name if connector else "none"}
