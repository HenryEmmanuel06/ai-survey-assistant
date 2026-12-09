"""Scope guards: origin allowlist enforcement."""
import pytest
from fastapi import HTTPException

from app.core.config import Settings
from app.research.scope import check_origin_allowed


def _settings(**kw) -> Settings:
    base = dict(
        app_env="test",
        supabase_url="https://x.supabase.co",
        supabase_anon_key="x",
        supabase_service_role_key="x",
        research_allowed_origins="",
        allow_unapproved_origins=False,
    )
    base.update(kw)
    return Settings(**base)


class TestOriginAllowlist:
    def test_env_origin_allowed(self):
        s = _settings(research_allowed_origins="https://sandbox.example.org")
        assert check_origin_allowed("https://sandbox.example.org/s", settings=s) \
            == "https://sandbox.example.org"

    def test_account_origin_allowed(self):
        s = _settings()
        assert check_origin_allowed(
            "https://sandbox.example.org/s",
            account_origins=["https://sandbox.example.org"], settings=s) \
            == "https://sandbox.example.org"

    def test_unlisted_origin_rejected(self):
        s = _settings(research_allowed_origins="https://a.example.org")
        with pytest.raises(HTTPException) as e:
            check_origin_allowed("https://b.example.org/s", settings=s)
        assert e.value.status_code == 403
