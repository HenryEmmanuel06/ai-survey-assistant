"""Mock survey environment schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel

QuestionType = Literal[
    "radio", "checkbox", "dropdown", "text", "textarea",
    "rating", "likert", "matrix", "multiple_choice",
]
ResponseStatus = Literal["in_progress", "completed", "validated_failed"]


class QuestionOption(BaseModel):
    label: str
    value: str


class QuestionConditional(BaseModel):
    depends_on_question_id: UUID
    expected_value: Any


class QuestionValidation(BaseModel):
    min_length: int | None = Field(default=None, ge=0)
    max_length: int | None = Field(default=None, ge=1)
    min: float | None = None
    max: float | None = None
    pattern: str | None = None


class QuestionCreate(BaseModel):
    order_index: int = Field(ge=0)
    page_index: int = Field(default=0, ge=0)
    type: QuestionType
    text: str = Field(min_length=1, max_length=2000)
    required: bool = False
    options: list[QuestionOption] = []
    rows: list[str] = []
    validation: QuestionValidation = QuestionValidation()
    conditional: QuestionConditional | None = None


class QuestionOut(ORMModel):
    id: UUID
    survey_id: UUID
    order_index: int
    page_index: int
    type: QuestionType
    text: str
    required: bool
    options: list[QuestionOption] = []
    rows: list[str] = []
    validation: dict[str, Any] = {}
    conditional: dict[str, Any] | None = None


class MockSurveyCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str | None = None
    config: dict[str, Any] = {}
    questions: list[QuestionCreate] = []


class MockSurveyUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = None
    config: dict[str, Any] | None = None


class MockSurveyOut(ORMModel):
    id: UUID
    user_id: UUID
    title: str
    description: str | None = None
    is_template: bool
    config: dict[str, Any] = {}
    created_at: datetime
    updated_at: datetime


class MockSurveyDetail(MockSurveyOut):
    questions: list[QuestionOut] = []


class ResponseSubmit(BaseModel):
    answers: dict[str, Any] = {}        # {question_id: value}
    test_profile_id: UUID | None = None
    job_id: UUID | None = None


class ResponseOut(ORMModel):
    id: UUID
    survey_id: UUID
    job_id: UUID | None = None
    test_profile_id: UUID | None = None
    answers: dict[str, Any] = {}
    validation_errors: list[dict[str, Any]] = []
    status: ResponseStatus
    completed_at: datetime | None = None
    created_at: datetime


class ValidationErrorItem(BaseModel):
    question_id: str
    message: str


class TestReport(BaseModel):
    """Automation testing report stored on the job and shown in the UI."""
    questions_processed: int = 0
    successful_interactions: int = 0
    failed_interactions: int = 0
    validation_errors: list[ValidationErrorItem] = []
    duration_seconds: float = 0
    screenshots: list[str] = []
    ai_tokens_used: int = 0
    ai_cost_usd: float = 0
    status: str = "completed"
    details: list[dict[str, Any]] = []
