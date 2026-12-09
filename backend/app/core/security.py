"""Supabase JWT verification and auth dependencies.

Verification strategy (Supabase asymmetric signing keys — ES256/RS256/EdDSA):
- Fetch the project's JWKS from {SUPABASE_URL}/auth/v1/.well-known/jwks.json,
  cached for an hour. On an unknown `kid` (signing-key rotation) the JWKS is
  force-refreshed once before failing.
- Local verification enforces signature, expiry, issuer
  ({SUPABASE_URL}/auth/v1 or SUPABASE_JWT_ISSUER) and audience
  (SUPABASE_JWT_AUDIENCE, default "authenticated").
- A token that fails strict verification is rejected — no fallback. The
  Supabase /auth/v1/user endpoint is only used when local verification is
  impossible (JWKS unreachable / key not yet published) or for legacy HS256
  tokens when SECRET_KEY is not configured.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import httpx
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import jwk, jwt

from app.core.config import Settings, get_settings
from app.core.logging import get_logger

log = get_logger(__name__)
_bearer = HTTPBearer(auto_error=False)

_JWKS_CACHE_TTL = 3600
_jwks_cache: dict[str, tuple[float, dict]] = {}

# Algorithms verifiable against the Supabase JWKS endpoint.
_ASYMMETRIC_ALGS = ("ES256", "RS256", "EdDSA", "ES384", "RS384")


@dataclass
class CurrentUser:
    id: str
    email: str
    role: str = "user"
    token: str = ""


def _issuer(s: Settings) -> str:
    return s.supabase_jwt_issuer or f"{s.supabase_url.rstrip('/')}/auth/v1"


async def _fetch_jwks(supabase_url: str, anon_key: str, *, force: bool = False) -> dict:
    """Fetch Supabase JWKS (cached 1h; force=True bypasses for key rotation)."""
    key = supabase_url
    cached = _jwks_cache.get(key)
    if cached and cached[0] > time.time() and not force:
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


def _find_key(jwks: dict, kid: str | None) -> dict | None:
    keys = jwks.get("keys", [])
    if kid is None:
        return keys[0] if len(keys) == 1 else None
    return next((k for k in keys if k.get("kid") == kid), None)


async def _verify_via_userinfo(token: str) -> dict | None:
    """Delegate verification to Supabase /auth/v1/user (infra fallback only)."""
    s = get_settings()
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(
                f"{s.supabase_url.rstrip('/')}/auth/v1/user",
                headers={"apikey": s.supabase_anon_key, "Authorization": f"Bearer {token}"},
            )
        if resp.status_code == 200:
            return resp.json()
        return None
    except httpx.HTTPError as exc:
        log.warning("userinfo verification unreachable: %s", exc)
        return None


async def _verify_asymmetric(token: str, alg: str, kid: str | None, s: Settings) -> dict:
    """Verify an asymmetrically-signed token against the project JWKS.

    Raises HTTPException 401 on any claim/signature failure — the token is
    strictly invalid. Raises KeyError/other exceptions when the signing key
    is unknown even after a JWKS rotation refresh or JWKS is unreachable,
    signalling the caller to fall back to userinfo verification.
    """
    jwks = await _fetch_jwks(s.supabase_url, s.supabase_anon_key)
    key_data = _find_key(jwks, kid)
    if key_data is None:
        # Signing-key rotation: force-refresh JWKS once before giving up.
        jwks = await _fetch_jwks(s.supabase_url, s.supabase_anon_key, force=True)
        key_data = _find_key(jwks, kid)
    if key_data is None:
        raise KeyError(f"unknown signing key kid={kid}")

    try:
        return jwt.decode(
            token,
            jwk.construct(key_data, algorithm=alg),
            algorithms=[alg],
            audience=s.supabase_jwt_audience,
            issuer=_issuer(s),
        )
    except Exception as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from exc


async def verify_token(token: str) -> dict:
    """Verify a Supabase access token. Returns claims dict."""
    s = get_settings()
    try:
        header = jwt.get_unverified_header(token)
    except Exception as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Malformed token") from exc

    alg = header.get("alg", "")
    kid = header.get("kid")
    claims: dict | None = None

    if alg in _ASYMMETRIC_ALGS:
        try:
            claims = await _verify_asymmetric(token, alg, kid, s)
        except HTTPException:
            raise
        except Exception as exc:
            # JWKS unreachable or signing key not published yet —
            # delegate validation to Supabase rather than trusting locally.
            log.warning("JWKS verification unavailable (%s); falling back to userinfo", exc)
            user = await _verify_via_userinfo(token)
            if user is None:
                raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from exc
            claims = {
                "sub": user.get("id"),
                "email": user.get("email"),
                "role": user.get("role", "authenticated"),
            }
    elif alg == "HS256":
        # Legacy Supabase shared-secret signing during key-rotation grace.
        if s.secret_key:
            try:
                claims = jwt.decode(
                    token,
                    s.secret_key,
                    algorithms=["HS256"],
                    audience=s.supabase_jwt_audience,
                    issuer=_issuer(s),
                )
            except Exception as exc:
                raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from exc
        else:
            user = await _verify_via_userinfo(token)
            if user is None:
                raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
            claims = {
                "sub": user.get("id"),
                "email": user.get("email"),
                "role": user.get("role", "authenticated"),
            }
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
