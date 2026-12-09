"""Application configuration with startup environment validation."""
from __future__ import annotations

import functools
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Application
    app_name: str = "AI Survey Assistant"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = True
    host: str = "0.0.0.0"
    port: int = 8000
    api_prefix: str = "/api/v1"

    # Security
    secret_key: str = ""  # legacy: only needed for HS256 tokens during key rotation
    cors_origins: str = "http://localhost:3000"
    frontend_url: str = "http://localhost:3000"  # public URL of the Next.js app

    # Supabase
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    # JWT verification against {supabase_url}/auth/v1/.well-known/jwks.json.
    # Overrides only needed for non-standard iss/aud; defaults match Supabase.
    supabase_jwt_audience: str = "authenticated"
    supabase_jwt_issuer: str = ""  # defaults to {supabase_url}/auth/v1

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # AI provider
    ai_provider: Literal["openai", "gemini"] = "openai"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-1.5-flash"

    # AI configuration
    ai_max_tokens: int = 2048
    ai_temperature: float = 0.2
    ai_timeout_seconds: int = 60
    ai_max_retries: int = 3
    ai_monthly_budget_usd: float = 25.0

    # Browser
    browser_headless: bool = True
    browser_timeout_ms: int = 30_000
    max_concurrent_sessions: int = 2

    # Automation security
    automation_mode: Literal["mock_only", "allowlist"] = "mock_only"
    allowed_automation_domains: str = "localhost,127.0.0.1"

    # Research configuration
    research_mode: bool = True
    research_environment: str = "sandbox"
    research_base_url: str = ""
    research_allowed_origins: str = ""
    research_authorization_reference: str = ""

    # Research restrictions
    require_approved_study_id: bool = True
    allow_live_paid_studies: bool = False
    allow_unapproved_origins: bool = False
    # When true, every research/automation origin must be loopback
    # (localhost, 127.x, *.localhost). Production participant platforms are
    # blocked unconditionally regardless of this flag.
    research_localhost_only: bool = False

    # Survey filtering defaults
    skip_camera_surveys: bool = True
    skip_microphone_surveys: bool = True
    skip_audio_recording: bool = True
    skip_video_recording: bool = True
    skip_file_uploads: bool = True
    skip_identity_verification: bool = True
    skip_external_software: bool = True

    # Research automation configuration
    automation_enabled: bool = False
    max_survey_duration_minutes: int = 30
    max_test_sessions_per_day: int = 10
    require_human_review: bool = True
    min_ai_confidence: float = 0.90
    session_encryption_key: str = ""
    # Cookie name the environment session token is injected as. Align with the
    # sandbox/replica platform's cookie (e.g. the replica of Prolific may use
    # "prolific_session"). Authorization: Bearer is always injected too.
    session_cookie_name: str = "session_token"

    # Research monitoring
    enable_audit_logs: bool = True
    enable_screenshots: bool = True
    emergency_stop_enabled: bool = True

    # Logging
    log_level: str = "INFO"

    # Rate limiting
    rate_limit_default: str = "100/minute"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def allowed_domain_list(self) -> list[str]:
        return [d.strip().lower() for d in self.allowed_automation_domains.split(",") if d.strip()]

    @property
    def research_origin_list(self) -> list[str]:
        """Origins authorized for research automation (scheme://host[:port])."""
        return [o.strip().rstrip("/") for o in self.research_allowed_origins.split(",") if o.strip()]

    def research_fail_closed_errors(self) -> list[str]:
        """Missing configuration that must block research automation (fail closed)."""
        if not self.research_mode:
            return []
        errors: list[str] = []
        if not self.research_allowed_origins.strip():
            errors.append("RESEARCH_ALLOWED_ORIGINS")
        if not self.research_base_url.strip():
            errors.append("RESEARCH_BASE_URL")
        if not self.research_authorization_reference.strip():
            errors.append("RESEARCH_AUTHORIZATION_REFERENCE")
        if not self.session_encryption_key.strip():
            errors.append("SESSION_ENCRYPTION_KEY")
        return errors

    @field_validator("api_prefix")
    @classmethod
    def _prefix_must_start_with_slash(cls, v: str) -> str:
        if not v.startswith("/"):
            raise ValueError("API_PREFIX must start with '/'")
        return v

    def validate_runtime(self) -> list[str]:
        """Return a list of missing critical settings (non-fatal in test env)."""
        missing: list[str] = []
        if self.app_env != "test":
            if not self.supabase_url:
                missing.append("SUPABASE_URL")
            if not self.supabase_anon_key:
                missing.append("SUPABASE_ANON_KEY")
            if not self.supabase_service_role_key:
                missing.append("SUPABASE_SERVICE_ROLE_KEY")
            # SECRET_KEY is optional: asymmetric tokens verify against JWKS;
            # legacy HS256 tokens fall back to the Supabase userinfo endpoint.
            if self.ai_provider == "openai" and not self.openai_api_key:
                missing.append("OPENAI_API_KEY")
            if self.ai_provider == "gemini" and not self.gemini_api_key:
                missing.append("GEMINI_API_KEY")
        # Research config is fail-closed per-request; in test env these are
        # deliberately unconfigured, so report but do not hard-fail here.
        if self.app_env != "test":
            missing.extend(self.research_fail_closed_errors())
        return missing


@functools.lru_cache
def get_settings() -> Settings:
    return Settings()
