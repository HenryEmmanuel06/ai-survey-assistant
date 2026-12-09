"""AI engine request/response schemas (validated model outputs)."""
from __future__ import annotations

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

QuestionClass = Literal[
    "radio", "checkbox", "dropdown", "text", "textarea",
    "rating", "likert", "matrix", "multiple_choice", "unknown",
]


class ExplainRequest(BaseModel):
    question_text: str = Field(min_length=1, max_length=5000)
    context: str | None = Field(default=None, max_length=5000)


class ExplainResponse(BaseModel):
    explanation: str
    answer_hint: str | None = None
    ambiguity_flags: list[str] = []


class ClassifyRequest(BaseModel):
    question_text: str = Field(min_length=1, max_length=5000)
    element_html: str | None = Field(default=None, max_length=10_000)


class ClassifyResponse(BaseModel):
    question_type: QuestionClass
    confidence: float = Field(ge=0, le=1)


class SummarizeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=20_000)
    max_sentences: int = Field(default=5, ge=1, le=20)


class SummarizeResponse(BaseModel):
    summary: str


class GenerateAnswerRequest(BaseModel):
    question_type: QuestionClass
    question_text: str = Field(min_length=1, max_length=5000)
    options: list[str] = []
    rows: list[str] = []
    persona: dict[str, Any] = {}


class GenerateAnswerResponse(BaseModel):
    answer: Any  # str | list[str] | dict[str, str]
    reasoning: str | None = None


class UsabilityIssue(BaseModel):
    severity: Literal["low", "medium", "high"]
    issue: str
    suggestion: str


class UsabilityAnalyzeRequest(BaseModel):
    questions: list[dict[str, Any]] = Field(min_length=1, max_length=200)


class UsabilityAnalyzeResponse(BaseModel):
    issues: list[UsabilityIssue] = []
    overall_score: float = Field(ge=0, le=10)


class UsageLogOut(BaseModel):
    id: UUID
    provider: str
    model: str
    operation: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost_usd: float
    latency_ms: int | None = None
    status: str
    created_at: Any


class UsageStatsOut(BaseModel):
    total_tokens: int
    total_cost_usd: float
    calls: int
    by_provider: dict[str, dict[str, float]]
    monthly_budget_usd: float
    budget_remaining_usd: float
