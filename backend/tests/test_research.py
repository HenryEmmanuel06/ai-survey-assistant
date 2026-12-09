"""Phase 2 tests: scope blocking, crypto roundtrip, filter engine, fail-closed config."""
from __future__ import annotations

import pytest
from fastapi import HTTPException

from app.core.config import Settings
from app.research.crypto import decrypt_credentials, encrypt_credentials
from app.research.filters import evaluate_survey
from app.research.scope import (
    check_origin_allowed,
    check_study_approved,
    origin_of,
    require_research_ready,
)

FULLY_CONFIGURED = dict(
    research_mode=True,
    research_allowed_origins="http://localhost:3000,https://sandbox.example.org",
    research_base_url="http://localhost:3000",
    research_authorization_reference="grant-2026-001",
    session_encryption_key="test-key-material-32bytes-long!",
    automation_enabled=True,
)


# ---------------- Scope: origins ----------------

def _settings(**kw):
    return Settings(app_env="test", secret_key="x" * 32, **{**FULLY_CONFIGURED, **kw})


def test_origin_of_normalizes():
    assert origin_of("https://Sandbox.Example.org/path?q=1") == "https://sandbox.example.org"
    assert origin_of("http://localhost:3000/mock-survey/x/take") == "http://localhost:3000"


def test_allowed_origin_passes():
    s = _settings()
    assert check_origin_allowed("https://sandbox.example.org/studies", settings=s) == \
        "https://sandbox.example.org"
    assert check_origin_allowed("http://localhost:3000/mock-survey/abc/take", settings=s) == \
        "http://localhost:3000"


def test_unapproved_origin_blocked():
    s = _settings()
    with pytest.raises(HTTPException) as exc:
        check_origin_allowed("https://evil.example.com", settings=s)
    assert exc.value.status_code == 403


def test_origin_via_account_authorization():
    s = _settings()
    assert check_origin_allowed(
        "https://extra.org/x", account_origins=["https://extra.org"], settings=s) == "https://extra.org"


def test_unapproved_origin_override_flag():
    s = _settings(allow_unapproved_origins=True)
    assert check_origin_allowed("https://anything.io", settings=s) == "https://anything.io"


# ---------------- Scope: approved studies ----------------

def test_approved_study_passes():
    s = _settings()
    check_study_approved("STUDY-1", ["STUDY-1", "STUDY-2"], settings=s)  # no raise


def test_unapproved_study_blocked():
    s = _settings()
    with pytest.raises(HTTPException) as exc:
        check_study_approved("NOT-APPROVED", ["STUDY-1"], settings=s)
    assert exc.value.status_code == 403


def test_study_check_disabled_by_flag():
    s = _settings(require_approved_study_id=False)
    check_study_approved("anything", [], settings=s)  # no raise


# ---------------- Fail-closed readiness ----------------

def test_research_ready_rejects_missing_config():
    s = _settings(research_allowed_origins="", research_base_url="")
    with pytest.raises(HTTPException) as exc:
        require_research_ready(s)
    assert exc.value.status_code == 503
    assert "fail-closed" in str(exc.value.detail).lower()


def test_research_ready_rejects_disabled_automation():
    s = _settings(automation_enabled=False)
    with pytest.raises(HTTPException) as exc:
        require_research_ready(s)
    assert exc.value.status_code == 403


def test_research_ready_rejects_disabled_mode():
    s = _settings(research_mode=False)
    with pytest.raises(HTTPException) as exc:
        require_research_ready(s)
    assert exc.value.status_code == 503


def test_research_ready_passes_when_configured():
    require_research_ready(_settings())  # no raise


def test_fail_closed_error_list():
    s = Settings(app_env="test", secret_key="x" * 32, research_mode=True,
                 research_allowed_origins="", research_base_url="",
                 research_authorization_reference="", session_encryption_key="")
    errors = s.research_fail_closed_errors()
    assert set(errors) == {
        "RESEARCH_ALLOWED_ORIGINS", "RESEARCH_BASE_URL",
        "RESEARCH_AUTHORIZATION_REFERENCE", "SESSION_ENCRYPTION_KEY",
    }


# ---------------- Credential crypto ----------------

def test_crypto_roundtrip(monkeypatch):
    import app.research.crypto as crypto
    monkeypatch.setattr(crypto, "get_settings",
                        lambda: _settings(session_encryption_key="any-passphrase"))
    payload = {"token": "secret-env-token", "environment": "sandbox"}
    blob = encrypt_credentials(payload)
    assert blob != "secret-env-token" and "secret-env-token" not in blob
    assert decrypt_credentials(blob) == payload


def test_crypto_tamper_rejected(monkeypatch):
    import app.research.crypto as crypto
    monkeypatch.setattr(crypto, "get_settings",
                        lambda: _settings(session_encryption_key="any-passphrase"))
    blob = encrypt_credentials({"token": "x"})
    from app.core.errors import AppError
    with pytest.raises(AppError):
        decrypt_credentials(blob[:-8] + "AAAAAAAA")


def test_crypto_requires_key(monkeypatch):
    import app.research.crypto as crypto
    monkeypatch.setattr(crypto, "get_settings",
                        lambda: _settings(session_encryption_key=""))
    from app.core.errors import AppError
    with pytest.raises(AppError):
        encrypt_credentials({"token": "x"})


# ---------------- Filter engine ----------------

_FILT = {
    "skip_camera": True, "skip_microphone": True, "skip_audio_recording": True,
    "skip_video_recording": True, "skip_file_uploads": True,
    "skip_external_software": True, "skip_identity_verification": True,
    "max_survey_duration_minutes": 30, "supported_question_types": ["radio", "text"],
    "max_sessions_per_day": 10, "min_ai_confidence": 0.9,
}


def _discovery(**kw):
    base = {
        "requires_camera": False, "requires_microphone": False,
        "requires_audio_recording": False, "requires_video_recording": False,
        "requires_file_upload": False, "requires_external_software": False,
        "requires_identity": False, "estimated_duration_minutes": 10,
        "question_categories": ["radio"], "eligibility": "eligible",
        "eligibility_confidence": 1.0,
    }
    return {**base, **kw}


def test_eligible_survey_allowed():
    d = evaluate_survey(_discovery(), _FILT)
    assert d.allowed and not d.needs_review


def test_camera_survey_skipped():
    d = evaluate_survey(_discovery(requires_camera=True), _FILT)
    assert not d.allowed and "camera" in d.reasons[0]


def test_microphone_survey_skipped():
    assert not evaluate_survey(_discovery(requires_microphone=True), _FILT).allowed


def test_identity_survey_skipped():
    assert not evaluate_survey(_discovery(requires_identity=True), _FILT).allowed


def test_duration_limit_enforced():
    d = evaluate_survey(_discovery(estimated_duration_minutes=45), _FILT)
    assert not d.allowed and "duration" in d.reasons[0]


def test_unsupported_question_types_skipped():
    d = evaluate_survey(_discovery(question_categories=["radio", "video_response"]), _FILT)
    assert not d.allowed and "unsupported" in d.reasons[0]


def test_unknown_eligibility_pauses_for_review():
    d = evaluate_survey(_discovery(eligibility="unknown", eligibility_confidence=0), _FILT)
    assert not d.allowed and d.needs_review


def test_low_confidence_pauses_for_review():
    d = evaluate_survey(_discovery(eligibility="eligible", eligibility_confidence=0.3), _FILT)
    assert not d.allowed and d.needs_review


def test_ineligible_blocked_without_review():
    d = evaluate_survey(_discovery(eligibility="ineligible", eligibility_confidence=1.0), _FILT)
    assert not d.allowed and not d.needs_review
