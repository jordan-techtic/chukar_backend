"""Health and readiness endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.openapi import PUBLIC_ERROR_RESPONSES
from app.db.session import get_db
from app.exceptions.domain import AppError
from app.schemas.health import HealthResponseData, HealthSuccessResponse
from app.services.secrets_service import SecretsService

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthSuccessResponse,
    operation_id="apiV1HealthCheck",
    summary="API health and database connectivity",
    description=(
        "Public readiness probe for the v1 API. Executes `SELECT 1` against PostgreSQL and "
        "returns infrastructure flags: S3 configuration, Prometheus monitoring, secrets manager "
        "type, and whether the configured secrets provider is reachable. Responds with 503 when "
        "the database is unreachable (code `DATABASE_UNAVAILABLE`)."
    ),
    responses={
        200: {"description": "Service and database are healthy."},
        503: PUBLIC_ERROR_RESPONSES[503],
        500: PUBLIC_ERROR_RESPONSES[500],
    },
)
def api_health_check(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> HealthSuccessResponse:
    """Versioned health probe with database connectivity verification."""
    try:
        db.execute(text("SELECT 1"))
        database_status = "connected"
    except SQLAlchemyError as exc:
        raise AppError(
            message="Database connectivity check failed.",
            code="DATABASE_UNAVAILABLE",
            status_code=503,
        ) from exc

    secrets_reachable = SecretsService(settings).verify_connectivity()
    return HealthSuccessResponse(
        message="Service is healthy.",
        data=HealthResponseData(
            status="ok",
            database=database_status,
            storage_configured=settings.s3_configured,
            monitoring_enabled=settings.monitoring_enabled,
            secret_manager_type=settings.secret_manager_type,
            secrets_manager_reachable=secrets_reachable,
        ),
    )