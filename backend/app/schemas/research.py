"""Pydantic schemas for Phase 2 research automation resources."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


# ---------------- Research accounts ----------------

class ResearchAccountCreate(BaseModel):
    label: str = Field(min_length=1, max_length=120)
    environment: str = "sandbox"
    base_url: str | None = None


class ResearchAccountUpdate(BaseModel):
    label: str | None = None
    base_url: str | None = None


class ResearchAccountOut(ORMModel):
    id: UUID
    user_id: UUID
    label: str
    environment: str
    base_url: str | None
    status: Literal["disconnected", "connecting", "connected", "expired", "error"]
    session_expires_at: datetime | None
    connected_at: datetime | None
    last_error: str | None
    created_at: datetime
    # NOTE: credentials_encrypted is intentionally never exposed.


class AccountConnectRequest(BaseModel):
    """Credentials for the approved environment's supported auth mechanism.

    For the sandbox connector this is an opaque token the environment issues.
    The payload is encrypted before persistence and never echoed back.
    """
    token: str = Field(min_length=1)
    expires_in_seconds: int = Field(default=3600, ge=60, le=86400)


# ---------------- Authorizations ----------------

class AuthorizationCreate(BaseModel):
    reference: str = Field(min_length=1, description="Authorization document/grant reference")
    scope_description: str = Field(min_length=1)
    allowed_origins: list[str] = Field(default_factory=list)
    approved_study_ids: list[str] = Field(default_factory=list)
    expires_at: datetime | None = None


class AuthorizationOut(ORMModel):
    id: UUID
    account_id: UUID
    user_id: UUID
    reference: str
    scope_description: str
    allowed_origins: list[str]
    approved_study_ids: list[str]
    granted_at: datetime
    expires_at: datetime | None
    created_at: datetime


# ---------------- Approved studies ----------------

class ApprovedStudyCreate(BaseModel):
    study_identifier: str = Field(min_length=1)
    name: str = Field(min_length=1)
    account_id: UUID | None = None
    enabled: bool = True
    notes: str | None = None


class ApprovedStudyUpdate(BaseModel):
    enabled: bool | None = None
    name: str | None = None
    notes: str | None = None


class ApprovedStudyOut(ORMModel):
    id: UUID
    user_id: UUID
    account_id: UUID | None
    study_identifier: str
    name: str
    enabled: bool
    notes: str | None
    created_at: datetime


# ---------------- Survey discoveries ----------------

class DiscoveryIn(BaseModel):
    """Manual/seeded discovery input (used by the simulator connector)."""
    external_id: str
    title: str
    description: str | None = None
    url: str
    estimated_duration_minutes: int | None = None
    device_requirements: dict[str, Any] = Field(default_factory=dict)
    requires_camera: bool = False
    requires_microphone: bool = False
    requires_audio_recording: bool = False
    requires_video_recording: bool = False
    requires_file_upload: bool = False
    requires_external_software: bool = False
    requires_identity: bool = False
    question_categories: list[str] = Field(default_factory=list)
    eligibility: Literal["eligible", "ineligible", "unknown", "review"] = "unknown"
    eligibility_confidence: float = Field(default=0, ge=0, le=1)
    metadata: dict[str, Any] = Field(default_factory=dict)


class DiscoveryOut(ORMModel):
    id: UUID
    user_id: UUID
    account_id: UUID | None
    external_id: str
    title: str
    description: str | None
    url: str
    estimated_duration_minutes: int | None
    device_requirements: dict[str, Any]
    requires_camera: bool
    requires_microphone: bool
    requires_audio_recording: bool
    requires_video_recording: bool
    requires_file_upload: bool
    requires_external_software: bool
    requires_identity: bool
    question_categories: list[str]
    eligibility: str
    eligibility_confidence: float
    metadata: dict[str, Any]
    discovered_at: datetime


class DiscoverRunOut(BaseModel):
    discovered: int
    updated: int
    source: str


# ---------------- Survey filters ----------------

class SurveyFiltersUpdate(BaseModel):
    skip_camera: bool | None = None
    skip_microphone: bool | None = None
    skip_audio_recording: bool | None = None
    skip_video_recording: bool | None = None
    skip_file_uploads: bool | None = None
    skip_external_software: bool | None = None
    skip_identity_verification: bool | None = None
    max_survey_duration_minutes: int | None = Field(default=None, ge=1, le=480)
    supported_question_types: list[str] | None = None
    max_sessions_per_day: int | None = Field(default=None, ge=1, le=100)
    min_ai_confidence: float | None = Field(default=None, ge=0, le=1)


class SurveyFiltersOut(ORMModel):
    id: UUID
    user_id: UUID
    skip_camera: bool
    skip_microphone: bool
    skip_audio_recording: bool
    skip_video_recording: bool
    skip_file_uploads: bool
    skip_external_software: bool
    skip_identity_verification: bool
    max_survey_duration_minutes: int
    supported_question_types: list[str]
    max_sessions_per_day: int
    min_ai_confidence: float


# ---------------- Synthetic profiles ----------------

class SyntheticProfileCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    age_range: str | None = None
    country: str | None = None
    occupation: str | None = None
    education: str | None = None
    employment_status: str | None = None
    interests: list[str] = Field(default_factory=list)
    household: dict[str, Any] = Field(default_factory=dict)
    tech_usage: dict[str, Any] = Field(default_factory=dict)
    attributes: dict[str, Any] = Field(default_factory=dict)


class SyntheticProfileUpdate(BaseModel):
    name: str | None = None
    age_range: str | None = None
    country: str | None = None
    occupation: str | None = None
    education: str | None = None
    employment_status: str | None = None
    interests: list[str] | None = None
    household: dict[str, Any] | None = None
    tech_usage: dict[str, Any] | None = None
    attributes: dict[str, Any] | None = None


class SyntheticProfileOut(ORMModel):
    id: UUID
    user_id: UUID
    name: str
    age_range: str | None
    country: str | None
    occupation: str | None
    education: str | None
    employment_status: str | None
    interests: list[str]
    household: dict[str, Any]
    tech_usage: dict[str, Any]
    attributes: dict[str, Any]
    created_at: datetime


# ---------------- Automation sessions ----------------

class ResearchSessionCreate(BaseModel):
    account_id: UUID
    synthetic_profile_id: UUID | None = None
    mode: Literal["manual_review", "autonomous"] = "manual_review"


class ResearchSessionOut(ORMModel):
    id: UUID
    user_id: UUID
    account_id: UUID | None
    synthetic_profile_id: UUID | None
    status: str
    mode: str
    current_url: str | None
    current_survey_id: UUID | None
    current_question: str | None
    questions_processed: int
    surveys_completed: int
    surveys_skipped: int
    surveys_failed: int
    ai_tokens_used: int
    ai_cost_usd: float
    human_interventions: int
    emergency_stop: bool
    error_message: str | None
    started_at: datetime | None
    ended_at: datetime | None
    created_at: datetime


class BrowserStateOut(BaseModel):
    """Live monitor snapshot for a session."""
    session_id: UUID
    status: str
    current_url: str | None
    current_survey_id: UUID | None
    current_question: str | None
    last_screenshot: str | None
    navigation_history: list[str]
    recent_events: list[dict[str, Any]]


class BrowserEventOut(ORMModel):
    id: UUID
    session_id: UUID
    event_type: str
    url: str | None
    action: str | None
    message: str | None
    screenshot_path: str | None
    detail: dict[str, Any]
    created_at: datetime


# ---------------- Results ----------------

class SurveyTestResultOut(ORMModel):
    id: UUID
    session_id: UUID
    discovery_id: UUID | None
    status: str
    answers: dict[str, Any]
    validation_report: dict[str, Any]
    synthetic_answers_flag: bool
    duration_seconds: float | None
    error_message: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime


class QuestionTestResultOut(ORMModel):
    id: UUID
    survey_test_result_id: UUID
    session_id: UUID
    question_identifier: str
    question_text: str | None
    question_type: str
    available_options: list[Any]
    synthetic_response: Any = None
    confidence: float | None
    validation_status: str
    page_index: int
    detail: dict[str, Any]
    created_at: datetime


class SkippedSurveyOut(ORMModel):
    id: UUID
    session_id: UUID
    discovery_id: UUID | None
    reason: str
    detail: dict[str, Any]
    created_at: datetime


# ---------------- Analytics ----------------

class ResearchAnalytics(BaseModel):
    surveys_discovered: int
    surveys_eligible: int
    surveys_completed: int
    surveys_failed: int
    surveys_skipped: int
    skip_reasons: dict[str, int]
    avg_completion_seconds: float
    question_classification_accuracy: float
    response_validation_accuracy: float
    ai_tokens_used: int
    ai_cost_usd: float
    human_interventions: int


class AuditLogOut(ORMModel):
    id: UUID
    action: str
    resource_type: str | None
    resource_id: UUID | None
    metadata: dict[str, Any]
    created_at: datetime
