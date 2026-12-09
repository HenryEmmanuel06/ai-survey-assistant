"""Survey discovery connector.

Two paths:
1. `RESEARCH_BASE_URL` set → attempt the environment's survey-listing endpoint
   (the sanctioned sandbox connector contract: GET {base}/api/v1/surveys).
   A public Prolific participant API does NOT exist — this is the documented
   integration point when an approved environment provides one.
2. Fallback → internal mock-survey simulator: each of the user's mock surveys
   becomes a survey_discovery pointing at the public take page. This keeps the
   whole pipeline exercisable without external systems.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from urllib.request import Request, urlopen

from app.core.config import get_settings
from app.core.logging import get_logger
from app.research.scope import (
    assert_localhost_only,
    assert_not_blocked_platform,
    is_blocked_platform,
    is_loopback,
)

log = get_logger(__name__)

_TIMEOUT = 5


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


def _question_categories(client, user_id: str, mock_survey_id: str) -> list[str]:  # noqa: ANN001
    rows = (
        client.table("mock_survey_questions").select("type")
        .eq("survey_id", mock_survey_id).eq("user_id", user_id).execute().data or []
    )
    return sorted({r["type"] for r in rows})


def _discover_from_environment(base_url: str) -> list[dict] | None:
    """Attempt the sanctioned environment connector; None when unavailable."""
    url = f"{base_url.rstrip('/')}/api/v1/surveys"
    try:
        req = Request(url, headers={"Accept": "application/json"})
        with urlopen(req, timeout=_TIMEOUT) as resp:  # noqa: S310 — allowlisted env URL
            data = json.loads(resp.read().decode())
        if isinstance(data, list):
            return data
    except Exception as exc:  # noqa: BLE001 — connector failure is non-fatal
        log.info("environment discovery unavailable at %s: %s", url, exc)
    return None


def _discover_from_simulator(client, user_id: str, frontend_url: str) -> list[dict]:  # noqa: ANN001
    surveys = (
        client.table("mock_surveys").select("*")
        .eq("user_id", user_id).order("created_at", desc=True).execute().data or []
    )
    out: list[dict] = []
    for s in surveys:
        out.append({
            "external_id": f"mock-{s['id']}",
            "title": s["title"],
            "description": s.get("description"),
            "url": f"{frontend_url.rstrip('/')}/mock-survey/{s['id']}/take",
            "estimated_duration_minutes": 10,
            "question_categories": _question_categories(client, user_id, s["id"]),
            "eligibility": "eligible",
            "eligibility_confidence": 1.0,
            "metadata": {"mock_survey_id": s["id"], "source": "internal-simulator"},
        })
    return out


def discover_surveys(client, user_id: str) -> dict:  # noqa: ANN001
    """Discover surveys; returns {'discovered', 'updated', 'source'}."""
    s = get_settings()
    found: list[dict] | None = None
    source = "environment"
    if s.research_base_url:
        # Guard the connector endpoint itself before any outbound request.
        assert_not_blocked_platform(s.research_base_url)
        assert_localhost_only(s.research_base_url, s)
        found = _discover_from_environment(s.research_base_url)
    if found is None:
        found = _discover_from_simulator(client, user_id, s.frontend_url)
        source = "internal-simulator"

    discovered = updated = 0
    now = datetime.now(timezone.utc).isoformat()
    for d in found:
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
    return {"discovered": discovered, "updated": updated, "source": source}
