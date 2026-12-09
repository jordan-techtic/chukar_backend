"""Health and readiness endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.services.secrets_service import SecretsService
from app.db.session import get_db
from app.exceptions.domain import AppError
from app.schemas.health import HealthResponseData, HealthSuccessResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthSuccessResponse,
    summary="API health and database connectivity",
    description=(
        "Returns service status and verifies PostgreSQL connectivity with `SELECT 1`. "
        "Responds with 503 when the database is unreachable."
    ),
    responses={
        200: {"description": "Service and database are healthy."},
        503: {"description": "Database connectivity check failed."},
        500: {"description": "Unexpected server error."},
    },
)
def api_health_check(db: Session = Depends(get_db)) -> HealthSuccessResponse:
    """Versioned health probe with database connectivity verification."""
    settings = get_settings()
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