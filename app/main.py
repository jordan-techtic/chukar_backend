"""ASGI application entry point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.exceptions.handlers import register_exception_handlers
from app.middleware.metrics import setup_prometheus_metrics
from app.middleware.rate_limit import RateLimitMiddleware
from app.middleware.request_context import RequestContextMiddleware
from app.middleware.request_logging import RequestLoggingMiddleware


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    configure_logging(settings)
    docs_enabled = settings.api_docs_enabled

    app = FastAPI(
        title="Chukar Backend API",
        description=(
            "Marketing calendar backend (FastAPI + PostgreSQL + JWT).\n\n"
            "## Authentication\n"
            "Protected routes require `Authorization: Bearer <access_token>`. "
            "Access tokens are local JWTs with `sub` set to the user UUID string. "
            "Marketing Team Member routes require role `marketing-team-member`.\n\n"
            "Public: `GET /api/v1/health`, `/api/v1/health/live`, `/api/v1/health/ready`."
        ),
        version="0.1.0",
        # API docs are off in production unless DOCS_ENABLED=true.
        openapi_url="/openapi.json" if docs_enabled else None,
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
    )

    # Starlette runs the LAST added middleware OUTERMOST. Order (outer -> inner):
    # CORS -> request logging -> rate limit. CORS must be outermost so 429/500
    # responses and preflights still carry CORS headers.
    # RequestContextMiddleware sits inside request logging so log lines carry request_id.
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(RateLimitMiddleware, settings=settings)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    register_exception_handlers(app)
    app.include_router(api_v1_router, prefix="/api/v1")
    # /metrics only when MONITORING_ENABLED=true and METRICS_TOKEN is set (bearer auth).
    setup_prometheus_metrics(app, settings)

    return app


app = create_app()