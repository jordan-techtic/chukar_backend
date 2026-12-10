"""FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.openapi import attach_openapi_metadata
from app.exceptions.handlers import register_exception_handlers


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Application lifespan hook."""
    yield


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title="Chukar Backend API",
        version="0.1.0",
        description="Marketing calendar backend API.",
        lifespan=lifespan,
    )
    register_exception_handlers(app)
    attach_openapi_metadata(app)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_v1_router, prefix="/api/v1")

    @app.get("/health", operation_id="rootHealthCheck", tags=["Health"])
    def root_health_check() -> dict[str, object]:
        """Public liveness probe without a database round-trip."""
        return {"success": True, "message": "Service is healthy.", "data": {"status": "ok"}}

    return app


app = create_app()