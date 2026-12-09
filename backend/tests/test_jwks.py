"""JWT verification tests: JWKS asymmetric path, claims, rotation, fallbacks."""
from __future__ import annotations

import base64
import time

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException
from jose import jwt

import app.core.security as security
from app.core.config import Settings

pytestmark = pytest.mark.asyncio

SUPABASE = "https://test.supabase.co"
ISSUER = f"{SUPABASE}/auth/v1"


def _b64u(n: int, length: int = 32) -> str:
    return base64.urlsafe_b64encode(n.to_bytes(length, "big")).rstrip(b"=").decode()


def _ec_keypair(kid: str) -> tuple[bytes, dict]:
    """Generate an ES256 keypair; returns (private PEM, public JWK dict)."""
    priv = ec.generate_private_key(ec.SECP256R1())
    pub = priv.public_key().public_numbers()
    pem = priv.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    jwk_pub = {
        "kty": "EC", "crv": "P-256", "kid": kid, "use": "sig", "alg": "ES256",
        "x": _b64u(pub.x), "y": _b64u(pub.y),
    }
    return pem, jwk_pub


def _token(pem: bytes, kid: str, iss: str = ISSUER, aud: str = "authenticated",
           exp_offset: int = 3600, **claims) -> str:
    now = int(time.time())
    payload = {
        "sub": "user-1", "email": "u@example.com", "iss": iss, "aud": aud,
        "iat": now, "exp": now + exp_offset, **claims,
    }
    return jwt.encode(payload, pem, algorithm="ES256", headers={"kid": kid})


def _settings(secret_key: str = "", **kw) -> Settings:
    return Settings(
        app_env="test", supabase_url=SUPABASE, supabase_anon_key="anon",
        supabase_service_role_key="svc", secret_key=secret_key, **kw)


@pytest.fixture
def jwks_env(monkeypatch):
    """Patch settings + JWKS fetch; returns state dict for per-test control."""
    state = {"jwks": {"keys": []}, "userinfo": None}
    settings = _settings()
    monkeypatch.setattr(security, "get_settings", lambda: settings)

    async def fake_fetch(url: str, anon: str, *, force: bool = False) -> dict:
        return state["jwks"]

    async def fake_userinfo(token: str):
        return state["userinfo"]

    monkeypatch.setattr(security, "_fetch_jwks", fake_fetch)
    monkeypatch.setattr(security, "_verify_via_userinfo", fake_userinfo)
    return state


def _expect_401(exc_info):
    assert exc_info.value.status_code == 401


# ---------------- Valid token ----------------

async def test_valid_es256_token_accepted(jwks_env):
    pem, pub = _ec_keypair("k1")
    jwks_env["jwks"] = {"keys": [pub]}
    claims = await security.verify_token(_token(pem, "k1"))
    assert claims["sub"] == "user-1"
    assert claims["iss"] == ISSUER


# ---------------- Claim validation ----------------

async def test_expired_token_rejected(jwks_env):
    pem, pub = _ec_keypair("k1")
    jwks_env["jwks"] = {"keys": [pub]}
    with pytest.raises(HTTPException) as exc:
        await security.verify_token(_token(pem, "k1", exp_offset=-10))
    _expect_401(exc)


async def test_wrong_audience_rejected(jwks_env):
    pem, pub = _ec_keypair("k1")
    jwks_env["jwks"] = {"keys": [pub]}
    with pytest.raises(HTTPException) as exc:
        await security.verify_token(_token(pem, "k1", aud="someone-else"))
    _expect_401(exc)


async def test_wrong_issuer_rejected(jwks_env):
    pem, pub = _ec_keypair("k1")
    jwks_env["jwks"] = {"keys": [pub]}
    with pytest.raises(HTTPException) as exc:
        await security.verify_token(
            _token(pem, "k1", iss="https://evil.example.com/auth/v1"))
    _expect_401(exc)


async def test_tampered_signature_rejected(jwks_env):
    sign_pem, _ = _ec_keypair("k1")
    _, other_pub = _ec_keypair("k1")  # JWKS holds a different key
    jwks_env["jwks"] = {"keys": [other_pub]}
    with pytest.raises(HTTPException) as exc:
        await security.verify_token(_token(sign_pem, "k1"))
    _expect_401(exc)


# ---------------- Rotation ----------------

async def test_key_rotation_triggers_jwks_refresh(monkeypatch, jwks_env):
    pem1, pub1 = _ec_keypair("k1")
    pem2, pub2 = _ec_keypair("k2")
    jwks_env["jwks"] = {"keys": [pub1]}

    # On forced refresh the rotated key set becomes available.
    async def fake_fetch(url: str, anon: str, *, force: bool = False) -> dict:
        if force:
            jwks_env["jwks"] = {"keys": [pub1, pub2]}
        return jwks_env["jwks"]

    monkeypatch.setattr(security, "_fetch_jwks", fake_fetch)
    claims = await security.verify_token(_token(pem2, "k2"))
    assert claims["sub"] == "user-1"


async def test_unknown_kid_after_refresh_falls_back_to_userinfo(jwks_env):
    pem, _ = _ec_keypair("ghost")
    jwks_env["jwks"] = {"keys": []}
    jwks_env["userinfo"] = {"id": "user-1", "email": "u@example.com", "role": "authenticated"}
    claims = await security.verify_token(_token(pem, "ghost"))
    assert claims["sub"] == "user-1"


async def test_unknown_kid_no_userinfo_rejected(jwks_env):
    pem, _ = _ec_keypair("ghost")
    jwks_env["jwks"] = {"keys": []}
    jwks_env["userinfo"] = None
    with pytest.raises(HTTPException) as exc:
        await security.verify_token(_token(pem, "ghost"))
    _expect_401(exc)


# ---------------- JWKS unreachable → userinfo fallback ----------------

async def test_jwks_unreachable_falls_back(monkeypatch, jwks_env):
    import httpx

    async def boom(url: str, anon: str, *, force: bool = False) -> dict:
        raise httpx.ConnectError("unreachable")

    monkeypatch.setattr(security, "_fetch_jwks", boom)
    jwks_env["userinfo"] = {"id": "user-1", "email": "u@example.com", "role": "authenticated"}
    pem, _ = _ec_keypair("k1")
    claims = await security.verify_token(_token(pem, "k1"))
    assert claims["sub"] == "user-1"


# ---------------- Legacy HS256 ----------------

async def test_hs256_with_secret(monkeypatch, jwks_env):
    settings = _settings(secret_key="legacy-secret")
    monkeypatch.setattr(security, "get_settings", lambda: settings)
    now = int(time.time())
    token = jwt.encode(
        {"sub": "u1", "iss": ISSUER, "aud": "authenticated", "exp": now + 600},
        "legacy-secret", algorithm="HS256")
    claims = await security.verify_token(token)
    assert claims["sub"] == "u1"


async def test_hs256_no_secret_userinfo_fallback(jwks_env):
    now = int(time.time())
    token = jwt.encode(
        {"sub": "u1", "iss": ISSUER, "aud": "authenticated", "exp": now + 600},
        "whatever", algorithm="HS256")
    jwks_env["userinfo"] = {"id": "u1", "email": "u@example.com"}
    claims = await security.verify_token(token)
    assert claims["sub"] == "u1"


async def test_hs256_no_secret_no_userinfo_rejected(jwks_env):
    now = int(time.time())
    token = jwt.encode(
        {"sub": "u1", "iss": ISSUER, "aud": "authenticated", "exp": now + 600},
        "whatever", algorithm="HS256")
    jwks_env["userinfo"] = None
    with pytest.raises(HTTPException) as exc:
        await security.verify_token(token)
    _expect_401(exc)


# ---------------- Malformed / unsupported ----------------

async def test_malformed_token_rejected(jwks_env):
    with pytest.raises(HTTPException) as exc:
        await security.verify_token("not-a-jwt")
    _expect_401(exc)


async def test_unsupported_alg_rejected(jwks_env):
    token = jwt.encode({"sub": "u1"}, "x", algorithm="HS512")
    with pytest.raises(HTTPException) as exc:
        await security.verify_token(token)
    _expect_401(exc)
