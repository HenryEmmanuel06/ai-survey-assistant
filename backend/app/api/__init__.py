"""Versioned API router aggregation."""
from __future__ import annotations

from fastapi import APIRouter

from app.api import (
    ai,
    automation,
    domains,
    earnings,
    health,
    mock_surveys,
    profiles,
    research,
    sessions,
    stats,
    studies,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(profiles.router)
api_router.include_router(studies.router)
api_router.include_router(earnings.router)
api_router.include_router(sessions.router)
api_router.include_router(automation.router)
api_router.include_router(mock_surveys.router)
api_router.include_router(mock_surveys.public_router)
api_router.include_router(ai.router)
api_router.include_router(stats.router)
api_router.include_router(research.router)
api_router.include_router(domains.router)
