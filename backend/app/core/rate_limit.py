"""Rate limiting via slowapi."""
from __future__ import annotations

from slowapi import Limiter
from slowapi.util import get_remote_address


def _key_func(request) -> str:  # noqa: ANN001 - slowapi passes Request
    # Prefer the authenticated user id when available so limits are per-user.
    user_id = getattr(request.state, "user_id", None)
    return str(user_id) if user_id else get_remote_address(request)


limiter = Limiter(key_func=_key_func)
