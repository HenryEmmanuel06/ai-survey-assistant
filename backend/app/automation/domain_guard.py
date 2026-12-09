"""Strict domain allowlist enforcement for the automation engine.

Rules:
- Only http/https schemes are allowed.
- The effective allowlist is the union of env-configured domains and enabled
  rows in the `allowed_domains` table (DB rows may only ever add localhost-style
  or explicitly admin-approved domains — admins manage them in the dashboard).
- Redirects are intercepted: every request is checked before it is issued;
  disallowed hosts are aborted.
- In `mock_only` mode, only domains in the configured allowlist are permitted
  regardless of DB rows... DB rows still count, but nothing outside the
  allowlist union is ever allowed.
"""
from __future__ import annotations

from urllib.parse import urlparse

from app.core.config import Settings, get_settings
from app.core.errors import ForbiddenDomainError
from app.research.scope import is_blocked_platform, is_loopback


def _host_of(url: str) -> str:
    parsed = urlparse(url if "://" in url else f"https://{url}")
    return (parsed.hostname or "").lower()


class DomainGuard:
    def __init__(self, extra_domains: list[str] | None = None,
                 settings: Settings | None = None) -> None:
        s = settings or get_settings()
        allowed = set(s.allowed_domain_list)
        if extra_domains:
            allowed |= {d.strip().lower() for d in extra_domains if d.strip()}
        self._allowed = allowed
        self._localhost_only = s.research_localhost_only

    @property
    def allowed(self) -> set[str]:
        return set(self._allowed)

    def is_allowed(self, url: str) -> bool:
        # Hard guard: production participant platforms are never reachable,
        # even when they appear in the configured or DB allowlists.
        if is_blocked_platform(url):
            return False
        if self._localhost_only and not is_loopback(url):
            return False
        parsed = urlparse(url if "://" in url else f"https://{url}")
        if parsed.scheme not in ("http", "https"):
            return False
        host = (parsed.hostname or "").lower()
        return host in self._allowed

    def assert_allowed(self, url: str) -> str:
        """Return the normalized hostname or raise ForbiddenDomainError."""
        if not self.is_allowed(url):
            raise ForbiddenDomainError(f"Navigation to '{_host_of(url)}' is not allowed")
        return _host_of(url)

    def attach(self, page) -> None:  # noqa: ANN001 - playwright Page
        """Abort any request (incl. redirects/subresources) to disallowed hosts."""
        async def _route(route) -> None:  # noqa: ANN001
            url = route.request.url
            if self.is_allowed(url):
                await route.continue_()
            else:
                await route.abort("blockedbyclient")

        page.route("**/*", _route)


def load_db_domains(service_client) -> list[str]:  # noqa: ANN001
    """Fetch enabled domains from the allowed_domains table (best effort)."""
    try:
        resp = service_client.table("allowed_domains").select("domain").eq("enabled", True).execute()
        return [r["domain"] for r in (resp.data or [])]
    except Exception:
        return []
