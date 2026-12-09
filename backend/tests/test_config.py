"""Environment variable validation tests."""
import pytest

from app.core.config import Settings


def test_defaults():
    s = Settings(app_env="test")
    assert s.api_prefix == "/api/v1"
    assert s.automation_mode == "mock_only"
    assert "localhost" in s.allowed_domain_list
    assert s.max_concurrent_sessions == 2


def test_api_prefix_must_start_with_slash():
    with pytest.raises(Exception):
        Settings(api_prefix="api/v1")


def test_cors_parsing():
    s = Settings(cors_origins="http://a.com, https://b.com ,,")
    assert s.cors_origin_list == ["http://a.com", "https://b.com"]


def test_allowed_domain_list_parsing():
    s = Settings(allowed_automation_domains=" localhost , 127.0.0.1 ,EXAMPLE.com ")
    assert s.allowed_domain_list == ["localhost", "127.0.0.1", "example.com"]


def test_validate_runtime_reports_missing():
    s = Settings(app_env="production", supabase_url="", secret_key="",
                 supabase_service_role_key="")
    missing = s.validate_runtime()
    assert "SUPABASE_URL" in missing
    assert "SUPABASE_SERVICE_ROLE_KEY" in missing
    # SECRET_KEY is optional — asymmetric tokens verify against JWKS.
    assert "SECRET_KEY" not in missing


def test_validate_runtime_test_env_silent():
    s = Settings(app_env="test")
    assert s.validate_runtime() == []


def test_ai_provider_key_required():
    s = Settings(app_env="production", ai_provider="gemini", gemini_api_key="")
    assert "GEMINI_API_KEY" in s.validate_runtime()
