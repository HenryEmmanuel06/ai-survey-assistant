"""Browser sessions, automation jobs and logs."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel

SessionStatus = Literal["starting", "active", "paused", "completed", "failed", "terminated"]
JobStatus = Literal["queued", "running", "paused", "completed", "failed", "cancelled"]


class SessionCreate(BaseModel):
    start_url: str = Field(min_length=1, max_length=2048)
    metadata: dict[str, Any] = {}


class SessionOut(ORMModel):
    id: UUID
    user_id: UUID
    status: SessionStatus
    start_url: str | None = None
    domain: str | None = None
    metadata: dict[str, Any] = {}
    started_at: datetime
    ended_at: datetime | None = None
    created_at: datetime


class JobCreate(BaseModel):
    mock_survey_id: UUID | None = None
    start_url: str | None = Field(default=None, max_length=2048)
    test_profile_id: UUID | None = None
    use_ai_answers: bool = True


class JobOut(ORMModel):
    id: UUID
    user_id: UUID
    session_id: UUID | None = None
    mock_survey_id: UUID | None = None
    test_profile_id: UUID | None = None
    status: JobStatus
    current_question_index: int = 0
    total_questions: int = 0
    progress_percent: float = 0
    error_message: str | None = None
    report: dict[str, Any] | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class LogOut(ORMModel):
    id: UUID
    job_id: UUID
    level: str
    event_type: str
    message: str
    metadata: dict[str, Any] = {}
    created_at: datetime


class AllowedDomainCreate(BaseModel):
    domain: str = Field(min_length=1, max_length=253)
    enabled: bool = True


class AllowedDomainOut(ORMModel):
    id: UUID
    domain: str
    enabled: bool
    created_at: datetime


class JobEvent(BaseModel):
    """SSE event payload for live job updates."""
    job_id: UUID
    status: JobStatus
    current_question_index: int = 0
    total_questions: int = 0
    progress_percent: float = 0
    current_question: str | None = None
    error_message: str | None = None
    report: dict[str, Any] | None = None
