"""Profiles, settings, notifications, test profiles."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class ProfileOut(ORMModel):
    id: UUID
    email: str
    full_name: str | None = None
    role: Literal["user", "admin"] = "user"
    avatar_url: str | None = None
    created_at: datetime


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=200)
    avatar_url: str | None = None


class SettingsOut(ORMModel):
    id: UUID
    user_id: UUID
    theme: Literal["light", "dark", "system"] = "system"
    preferred_ai_provider: Literal["openai", "gemini"] | None = None
    monthly_ai_budget_usd: float = 10.0
    notifications_enabled: bool = True
    created_at: datetime
    updated_at: datetime


class SettingsUpdate(BaseModel):
    theme: Literal["light", "dark", "system"] | None = None
    preferred_ai_provider: Literal["openai", "gemini"] | None = None
    monthly_ai_budget_usd: float | None = Field(default=None, ge=0, le=10_000)
    notifications_enabled: bool | None = None


class NotificationOut(ORMModel):
    id: UUID
    type: str
    title: str
    body: str | None = None
    read: bool = False
    metadata: dict[str, Any] = {}
    created_at: datetime


class NotificationUpdate(BaseModel):
    read: bool


class TestProfileCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    demographics: dict[str, Any] = {}
    preferences: dict[str, Any] = {}


class TestProfileOut(ORMModel):
    id: UUID
    user_id: UUID
    name: str
    demographics: dict[str, Any] = {}
    preferences: dict[str, Any] = {}
    created_at: datetime


class TestProfileUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    demographics: dict[str, Any] | None = None
    preferences: dict[str, Any] | None = None
