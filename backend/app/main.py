"""FastAPI application entrypoint."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.responses import JSONResponse

from app import __version__
from app.api import api_router
from app.automation.events import bus
from app.automation.session_manager import manager as session_manager
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import get_logger, setup_logging
from app.core.rate_limit import limiter

log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    missing = settings.validate_runtime()
    if missing:
        log.warning("missing environment configuration: %s", ", ".join(missing))
    await bus.connect()
    yield
    await session_manager.shutdown()


def create_app() -> FastAPI:
    settings = get_settings()
    setup_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        debug=settings.debug,
        lifespan=lifespan,
        docs_url="/docs",
        openapi_url="/openapi.json",
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Rate limiting
    app.state.limiter = limiter
    app.add_middleware(SlowAPIMiddleware)

    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(request, exc):  # noqa: ANN001
        return JSONResponse(
            {"error": {"code": "rate_limited", "message": "Too many requests", "detail": {}}},
            status_code=429,
        )

    register_exception_handlers(app)

    # Versioned API
    app.include_router(api_router, prefix=settings.api_prefix)

    # Unversioned health alias for Render health checks
    from app.api.health import health
    app.get("/health", include_in_schema=False)(health)

    return app


app = create_app()
