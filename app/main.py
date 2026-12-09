"""FastAPI application entrypoint."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.exceptions.handlers import register_exception_handlers
from app.middleware.metrics import setup_prometheus_metrics
from app.middleware.rate_limit import RateLimitMiddleware
from app.middleware.request_logging import RequestLoggingMiddleware
from app.schemas.common import ApiSuccessResponse


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Application lifespan hook."""
    settings = get_settings()
    setup_logging(settings)
    yield


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title="Chukar Backend API",
        version="0.1.0",
        description="Marketing calendar backend with S3 object storage for exports and assets.",
        lifespan=lifespan,
    )
    register_exception_handlers(app)
    app.add_middleware(RateLimitMiddleware, settings=settings)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_v1_router, prefix="/api/v1")
    setup_prometheus_metrics(app, settings)

    @app.get(
        "/health",
        response_model=ApiSuccessResponse[dict],
        tags=["Health"],
        summary="Service health check",
        description="Returns service status and whether S3 object storage is configured.",
    )
    def health_check() -> ApiSuccessResponse[dict]:
        """Liveness probe."""
        live_settings = get_settings()
        return ApiSuccessResponse(
            message="Service is healthy.",
            data={
                "status": "ok",
                "storage_configured": live_settings.s3_configured,
                "monitoring_enabled": live_settings.monitoring_enabled,
            },
        )

    return app


app = create_app()