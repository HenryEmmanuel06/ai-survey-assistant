"""Supabase JWT verification and auth dependencies."""
from __future__ import annotations

import time
from dataclasses import dataclass

import httpx
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import jwk, jwt

from app.core.config import get_settings
from app.core.logging import get_logger

log = get_logger(__name__)
_bearer = HTTPBearer(auto_error=False)

_JWKS_CACHE_TTL = 3600
_jwks_cache: dict[str, tuple[float, dict]] = {}


@dataclass
class CurrentUser:
    id: str
    email: str
    role: str = "user"
    token: str = ""


async def _fetch_jwks(supabase_url: str, anon_key: str) -> dict:
    """Fetch Supabase JWKS for ES256-signed tokens (newer projects)."""
    key = supabase_url
    cached = _jwks_cache.get(key)
    if cached and cached[0] > time.time():
        return cached[1]
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(
            f"{supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json",
            headers={"apikey": anon_key},
        )
        resp.raise_for_status()
        data = resp.json()
    _jwks_cache[key] = (time.time() + _JWKS_CACHE_TTL, data)
    return data


async def _verify_via_userinfo(token: str) -> dict | None:
    """Fallback: validate token by calling Supabase /auth/v1/user."""
    s = get_settings()
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(
            f"{s.supabase_url.rstrip('/')}/auth/v1/user",
            headers={"apikey": s.supabase_anon_key, "Authorization": f"Bearer {token}"},
        )
        if resp.status_code == 200:
            return resp.json()
        return None


async def verify_token(token: str) -> dict:
    """Verify a Supabase access token. Returns claims dict."""
    s = get_settings()
    try:
        header = jwt.get_unverified_header(token)
    except Exception as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Malformed token") from exc

    alg = header.get("alg", "")
    claims: dict | None = None

    if alg == "HS256":
        # Legacy Supabase JWT secret signing (symmetric).
        if not s.secret_key:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token verification unavailable")
        try:
            claims = jwt.decode(
                token,
                s.secret_key,
                algorithms=["HS256"],
                audience="authenticated",
            )
        except Exception as exc:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from exc
    elif alg in ("ES256", "RS256", "EdDSA"):
        try:
            jwks = await _fetch_jwks(s.supabase_url, s.supabase_anon_key)
            key_data = next((k for k in jwks.get("keys", []) if k.get("kid") == header.get("kid")), None)
            if key_data is None:
                raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unknown signing key")
            key = jwk.construct(key_data)
            claims = jwt.decode(token, key, algorithms=[alg], options={"verify_aud": False})
        except HTTPException:
            raise
        except Exception:
            # Fall back to userinfo endpoint for robustness.
            user = await _verify_via_userinfo(token)
            if user is None:
                raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
            claims = {"sub": user.get("id"), "email": user.get("email"), "role": user.get("role", "authenticated")}
    else:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, f"Unsupported token algorithm: {alg}")

    if not claims or not claims.get("sub"):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token claims")
    return claims


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> CurrentUser:
    # EventSource (SSE) cannot send headers, so also accept ?token=.
    token = credentials.credentials if credentials else request.query_params.get("token")
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing bearer token")
    claims = await verify_token(token)
    app_meta = claims.get("app_metadata") or {}
    role = app_meta.get("role") or claims.get("user_role") or "user"
    user = CurrentUser(
        id=claims["sub"],
        email=claims.get("email", ""),
        role=role,
        token=token,
    )
    request.state.user_id = user.id
    return user


async def get_admin_user(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Administrator access required")
    return user
