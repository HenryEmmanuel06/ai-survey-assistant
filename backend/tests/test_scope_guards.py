"""Scope guards: localhost-only mode + origin allowlist enforcement."""
import pytest
from fastapi import HTTPException

from app.automation.domain_guard import DomainGuard
from app.core.config import Settings
from app.research.scope import (
    assert_localhost_only,
    check_origin_allowed,
    is_loopback,
)


def _settings(**kw) -> Settings:
    base = dict(
        app_env="test",
        supabase_url="https://x.supabase.co",
        supabase_anon_key="x",
        supabase_service_role_key="x",
        research_localhost_only=False,
        research_allowed_origins="",
        allow_unapproved_origins=False,
    )
    base.update(kw)
    return Settings(**base)


class TestLoopback:
    @pytest.mark.parametrize("url", [
        "http://localhost:3000/x",
        "https://127.0.0.1:8080/x",
        "http://127.0.5.9/x",
        "http://app.localhost/x",
        "http://[::1]:3000/x",
    ])
    def test_loopback(self, url):
        assert is_loopback(url) is True

    @pytest.mark.parametrize("url", [
        "https://aisurvey-pro.vercel.app",
        "https://sandbox.example.org",
        "http://192.168.1.10/x",  # LAN, not loopback
    ])
    def test_not_loopback(self, url):
        assert is_loopback(url) is False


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


class TestLocalhostOnly:
    def test_flag_off_allows_external_allowlisted(self):
        s = _settings(research_localhost_only=False,
                      research_allowed_origins="https://sandbox.example.org")
        assert check_origin_allowed("https://sandbox.example.org/s", settings=s) \
            == "https://sandbox.example.org"

    def test_flag_on_blocks_external(self):
        s = _settings(research_localhost_only=True,
                      research_allowed_origins="https://sandbox.example.org")
        with pytest.raises(HTTPException) as e:
            check_origin_allowed("https://sandbox.example.org/s", settings=s)
        assert e.value.status_code == 403

    def test_flag_on_allows_loopback(self):
        s = _settings(research_localhost_only=True,
                      research_allowed_origins="http://localhost:3000")
        assert check_origin_allowed("http://localhost:3000/s", settings=s) \
            == "http://localhost:3000"
        assert_localhost_only("http://127.0.0.1:8000/t", s)  # no raise

    def test_guard_respects_flag(self):
        s = _settings(research_localhost_only=True,
                      allowed_automation_domains="localhost,example.com")
        g = DomainGuard(settings=s)
        assert g.is_allowed("http://localhost:3000/x") is True
        assert g.is_allowed("https://example.com/x") is False  # not loopback
