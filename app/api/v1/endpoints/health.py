"""API health endpoints."""

from __future__ import annotations

from fastapi import APIRouter, status

from app.core.openapi import COMMON_ERROR_RESPONSES
from app.db.session import check_database_connectivity
from app.schemas.health import HealthSuccessResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    operation_id="apiV1HealthCheck",
    summary="API v1 readiness check",
    description=(
        "Public readiness probe under /api/v1. Executes a database connectivity check "
        "when configured. Always returns HTTP 200; inspect `data.database` for DB status."
    ),
    status_code=status.HTTP_200_OK,
    response_model=HealthSuccessResponse,
    responses={500: COMMON_ERROR_RESPONSES[500]},
)
def api_v1_health_check() -> HealthSuccessResponse:
    """Public readiness probe for the v1 API."""
    db_ok = False
    try:
        db_ok = check_database_connectivity()
    except Exception:  # noqa: BLE001
        db_ok = False
    message = "Service is healthy." if db_ok else "Service is up; database check failed."
    return HealthSuccessResponse(
        message=message,
        data={"database": db_ok},
    )
