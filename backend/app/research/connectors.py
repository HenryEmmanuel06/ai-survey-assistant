"""Study-platform connector interface and registry.

Every environment the session runner can drive is reached through a connector
implementing the same contract::

    authenticate()  -> validate/store environment credentials
    list_studies()  -> discoverable surveys [{external_id, title, url, ...}]

downstream stages (navigate -> detect questions -> answer -> submit) are
platform-agnostic and live in app.research.runner. This mirrors the real
paid-platform flow (auth -> discover -> take -> submit) — the platform-specific
surface is exactly this module.

Implementations:
- EnvironmentConnector: the sanctioned sandbox contract
  (GET {base}/api/v1/surveys). This is the documented integration point for
  any approved external environment.
- SimulatorConnector:   internal mock-survey simulator; exercises the whole
  pipeline with zero external calls.
- ParticipantPlatformConnector: documented slot for production participant
  platforms (prolific.*, mturk.com, ...). It is intentionally NOT implemented:
  no sanctioned participant API exists, and those platforms are permanently
  blocked in app.research.scope anyway. Instantiating raises ConnectorError.
"""
from __future__ import annotations

import json
from typing import Protocol
from urllib.request import Request, urlopen

from app.core.config import get_settings
from app.core.logging import get_logger

log = get_logger(__name__)

_TIMEOUT = 5

_ENVIRONMENTS_BLOCKED = {"participant", "production", "prolific", "mturk", "live"}


class ConnectorError(RuntimeError):
    """Raised when a connector cannot be constructed for the environment."""


class StudyPlatformConnector(Protocol):
    """The contract every study-platform connector must satisfy."""

    name: str

    def list_studies(self) -> list[dict] | None:
        """Return discoverable surveys, or None when the source is unavailable.

        Each item must carry at least: external_id, title, url. Optional keys
        follow the survey_discoveries table (description, eligibility,
        question_categories, requires_*, metadata, ...).
        """
        ...


class EnvironmentConnector:
    """Sanctioned external environment: GET {base}/api/v1/surveys."""

    name = "environment"

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def list_studies(self) -> list[dict] | None:
        url = f"{self.base_url}/api/v1/surveys"
        try:
            req = Request(url, headers={"Accept": "application/json"})
            with urlopen(req, timeout=_TIMEOUT) as resp:  # noqa: S310 — allowlisted env URL
                data = json.loads(resp.read().decode())
            if isinstance(data, list):
                return data
        except Exception as exc:  # noqa: BLE001 — connector failure is non-fatal
            log.info("environment discovery unavailable at %s: %s", url, exc)
        return None


class SimulatorConnector:
    """Internal mock-survey simulator; no external calls."""

    name = "internal-simulator"

    def __init__(self, client, user_id: str, frontend_url: str) -> None:  # noqa: ANN001
        self._client = client
        self._user_id = user_id
        self._frontend_url = frontend_url

    def _question_categories(self, mock_survey_id: str) -> list[str]:
        rows = (
            self._client.table("mock_survey_questions").select("type")
            .eq("survey_id", mock_survey_id).eq("user_id", self._user_id)
            .execute().data or []
        )
        return sorted({r["type"] for r in rows})

    def list_studies(self) -> list[dict]:
        surveys = (
            self._client.table("mock_surveys").select("*")
            .eq("user_id", self._user_id)
            .order("created_at", desc=True).execute().data or []
        )
        return [{
            "external_id": f"mock-{s['id']}",
            "title": s["title"],
            "description": s.get("description"),
            "url": f"{self._frontend_url.rstrip('/')}/mock-survey/{s['id']}/take",
            "estimated_duration_minutes": 10,
            "question_categories": self._question_categories(s["id"]),
            "eligibility": "eligible",
            "eligibility_confidence": 1.0,
            "metadata": {"mock_survey_id": s["id"], "source": self.name},
        } for s in surveys]


class ParticipantPlatformConnector:
    """Documented slot for production participant platforms — NOT implemented.

    A real connector here would need platform authentication plus a study
    listing source. No sanctioned participant API exists for prolific.* /
    mturk.*, so this connector can never be constructed; scope.py separately
    hard-blocks those hosts at every gate.
    """

    name = "participant-platform"

    def __init__(self, base_url: str, **_: object) -> None:
        raise ConnectorError(
            f"No participant-platform connector exists for '{base_url}'. "
            "Production participant platforms are permanently blocked "
            "(app.research.scope.BLOCKED_PARTICIPANT_PLATFORMS) and provide no "
            "sanctioned participant API. Use a sandbox environment or the "
            "internal simulator connector."
        )


def get_connector(client=None, user_id: str | None = None,  # noqa: ANN001
                  settings=None) -> StudyPlatformConnector | None:
    """Resolve the connector for the configured research environment.

    Returns the environment connector when RESEARCH_BASE_URL is set, else the
    internal simulator. Raises ConnectorError for participant-platform
    environments — those are unreachable by design.
    """
    s = settings or get_settings()
    env = (s.research_environment or "").strip().lower()
    if env in _ENVIRONMENTS_BLOCKED:
        raise ConnectorError(
            f"RESEARCH_ENVIRONMENT={env!r} targets a participant platform. "
            "Only 'sandbox' / sanctioned environments are supported.")

    if s.research_base_url:
        return EnvironmentConnector(s.research_base_url)
    if client is not None and user_id is not None:
        return SimulatorConnector(client, user_id, s.frontend_url)
    return None
