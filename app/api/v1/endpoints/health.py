"""Health check endpoint."""

from fastapi import APIRouter, status

from app.db.session import check_database_connectivity
from app.schemas.health import HealthData, HealthSuccessResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Service health check",
    description=(
        "Returns service availability and PostgreSQL connectivity. "
        "Used by load balancers and deployment pipelines."
    ),
    responses={
        200: {
            "description": "Service is reachable.",
            "model": HealthSuccessResponse,
        },
        500: {
            "description": "Unexpected server error.",
            "content": {
                "application/json": {
                    "example": {
                        "success": False,
                        "message": "Internal server error.",
                        "error": {"code": "INTERNAL_SERVER_ERROR", "details": None},
                        "detail": "Internal server error.",
                    }
                }
            },
        },
    },
)
def get_health() -> HealthSuccessResponse:
    """Return health status including database connectivity."""
    database_status = "connected" if check_database_connectivity() else "unavailable"
    return HealthSuccessResponse(
        message="Service is healthy.",
        data=HealthData(status="ok", database=database_status),
    )