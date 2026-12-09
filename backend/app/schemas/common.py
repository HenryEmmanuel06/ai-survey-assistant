"""Shared schema primitives."""
from __future__ import annotations

from datetime import datetime
from typing import Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ListResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int


class Timestamped(ORMModel):
    id: UUID
    created_at: datetime


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str
    environment: str


class MessageResponse(BaseModel):
    message: str


class PageParams(BaseModel):
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)
