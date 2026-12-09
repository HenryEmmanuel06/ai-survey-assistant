"""Study tracker and earnings schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl

from app.schemas.common import ORMModel

StudyStatus = Literal["pending", "in_progress", "completed", "rejected", "abandoned"]
PaymentStatus = Literal["unpaid", "pending", "paid"]


class StudyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=300)
    platform: str = Field(default="other", max_length=100)
    url: str | None = None
    researcher_name: str | None = Field(default=None, max_length=200)
    estimated_duration_minutes: int | None = Field(default=None, ge=0, le=24 * 60)
    reward_amount: float = Field(default=0, ge=0)
    currency: str = Field(default="GBP", max_length=3)
    status: StudyStatus = "pending"
    completed_at: datetime | None = None
    payment_status: PaymentStatus = "unpaid"
    notes: str | None = None


class StudyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=300)
    platform: str | None = None
    url: str | None = None
    researcher_name: str | None = None
    estimated_duration_minutes: int | None = Field(default=None, ge=0, le=24 * 60)
    reward_amount: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, max_length=3)
    status: StudyStatus | None = None
    completed_at: datetime | None = None
    payment_status: PaymentStatus | None = None
    notes: str | None = None


class StudyOut(ORMModel):
    id: UUID
    user_id: UUID
    name: str
    platform: str
    url: str | None = None
    researcher_name: str | None = None
    estimated_duration_minutes: int | None = None
    reward_amount: float = 0
    currency: str = "GBP"
    status: StudyStatus
    completed_at: datetime | None = None
    payment_status: PaymentStatus
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class EarningCreate(BaseModel):
    study_id: UUID | None = None
    amount: float = Field(ge=0)
    currency: str = Field(default="GBP", max_length=3)
    source: str = Field(default="manual", max_length=100)
    status: PaymentStatus = "pending"
    earned_at: datetime | None = None


class EarningUpdate(BaseModel):
    amount: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, max_length=3)
    status: PaymentStatus | None = None
    earned_at: datetime | None = None


class EarningOut(ORMModel):
    id: UUID
    user_id: UUID
    study_id: UUID | None = None
    amount: float
    currency: str
    source: str
    status: PaymentStatus
    earned_at: datetime
    created_at: datetime


class EarningsPeriodTotal(BaseModel):
    period: str
    total: float
    count: int
    currency: str = "GBP"


class EarningsSummary(BaseModel):
    daily: list[EarningsPeriodTotal]
    weekly: list[EarningsPeriodTotal]
    monthly: list[EarningsPeriodTotal]
    total_earned: float
    currency: str = "GBP"
