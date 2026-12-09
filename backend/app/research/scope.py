"""Research authorization scope enforcement — fail closed by default.

Two independent gates:
1. Origin gate: RESEARCH_ALLOWED_ORIGINS (env) + per-account authorization rows.
2. Study gate: REQUIRE_APPROVED_STUDY_ID env + approved_studies table.
Both must pass for automation to touch a survey.
"""
from __future__ import annotations

from urllib.parse import urlparse

from fastapi import HTTPException

from app.core.config import Settings, get_settings

# Production paid-participant platforms. Permanently blocked in every gate —
# no allowlist, authorization row, or env flag can ever re-enable them. The
# connector architecture targets sanctioned sandboxes / local mock sites only.
BLOCKED_PARTICIPANT_PLATFORMS = (
    "prolific.com",
    "prolific.co",
    "prolific.ac",
    "mturk.com",
)

_LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}


def _host(url: str) -> str:
    return (urlparse(url if "://" in url else f"https://{url}").hostname or "").lower()


def is_blocked_platform(url: str) -> bool:
    """True when the URL belongs to a production participant platform."""
    host = _host(url)
    return any(host == d or host.endswith(f".{d}") for d in BLOCKED_PARTICIPANT_PLATFORMS)


def is_loopback(url: str) -> bool:
    """True when the URL targets localhost/loopback only."""
    host = _host(url)
    return host in _LOOPBACK_HOSTS or host.startswith("127.") or host.endswith(".localhost")


def assert_not_blocked_platform(url: str) -> None:
    """Raise 403 when the URL targets a production participant platform.

    Hard guard, unconditional: automation may only ever run against local
    mock environments and explicitly sanctioned sandboxes — never real
    paid-participant platforms.
    """
    if is_blocked_platform(url):
        raise HTTPException(
            403,
            f"'{_host(url)}' is a production participant platform and is "
            "permanently blocked. Automation is restricted to localhost/mock "
            "and sanctioned sandbox environments.",
        )


def assert_localhost_only(url: str, settings: Settings | None = None) -> None:
    """Raise 403 when RESEARCH_LOCALHOST_ONLY is on and the URL isn't loopback."""
    s = settings or get_settings()
    if s.research_localhost_only and not is_loopback(url):
        raise HTTPException(
            403,
            f"RESEARCH_LOCALHOST_ONLY is enabled — '{_host(url)}' is not a "
            "loopback origin. Point RESEARCH_BASE_URL / account base_url at a "
            "localhost mock site, or disable the flag for a sanctioned sandbox.",
        )


def require_research_ready(settings: Settings | None = None) -> None:
    """Fail closed: reject when research configuration is incomplete."""
    s = settings or get_settings()
    if not s.research_mode:
        raise HTTPException(503, "Research mode is disabled (RESEARCH_MODE=false)")
    errors = s.research_fail_closed_errors()
    if errors:
        raise HTTPException(
            503,
            f"Research environment not configured: missing {', '.join(errors)}. "
            "Automation is disabled (fail-closed).",
        )
    if not s.automation_enabled:
        raise HTTPException(
            403, "AUTOMATION_ENABLED=false — enable it explicitly to run research automation")


def origin_of(url: str) -> str:
    """Normalize a URL to 'scheme://host[:port]'."""
    p = urlparse(url if "://" in url else f"https://{url}")
    if not p.hostname:
        return ""
    port = f":{p.port}" if p.port else ""
    return f"{p.scheme.lower()}://{p.hostname.lower()}{port}"


def check_origin_allowed(url: str, account_origins: list[str] | None = None,
                         settings: Settings | None = None) -> str:
    """Return the normalized origin if allowed, else raise 403.

    When ALLOW_UNAPPROVED_ORIGINS=false, the origin must appear in either the
    env allowlist or the account's recorded authorization origins.
    """
    s = settings or get_settings()
    # Hard guards first: denylist + localhost-only beat every allowlist.
    assert_not_blocked_platform(url)
    assert_localhost_only(url, s)
    origin = origin_of(url)
    env_origins = s.research_origin_list
    auth_origins = [o.rstrip("/") for o in (account_origins or [])]
    if origin in env_origins or origin in auth_origins:
        return origin
    if s.allow_unapproved_origins:
        return origin
    raise HTTPException(
        403, f"Origin '{origin}' is not in the approved research allowlist")


def check_study_approved(study_identifier: str, approved_ids: list[str],
                         settings: Settings | None = None) -> None:
    """Raise 403 unless the study id is on the approved list (when required)."""
    s = settings or get_settings()
    if not s.require_approved_study_id:
        return
    if study_identifier in approved_ids:
        return
    raise HTTPException(
        403, f"Study '{study_identifier}' is outside the approved research scope")
