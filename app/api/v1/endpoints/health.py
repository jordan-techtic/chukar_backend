"""Health check endpoints (legacy combined check, liveness, readiness)."""

from fastapi import APIRouter, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from app.db.session import check_database_connectivity
from app.schemas.health import (
    HealthData,
    HealthSuccessResponse,
    HealthUnavailableResponse,
    ProbeData,
    ProbeResponse,
)

router = APIRouter(tags=["Health"])

_UNAVAILABLE_MESSAGE = "Service unavailable: database is not reachable."
_UNAVAILABLE_ERROR = {"code": "SERVICE_UNAVAILABLE", "details": {"database": "unavailable"}}


def _unavailable(body: dict) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content=jsonable_encoder(body),
    )


@router.get(
    "/health",
    response_model=HealthSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Service health check",
    description=(
        "Returns service availability and PostgreSQL connectivity. Responds 503 (same "
        "envelope, `success=false`) when the database is unreachable so load balancers "
        "stop routing traffic."
    ),
    responses={
        200: {"description": "Service and database are reachable."},
        503: {"description": "Database unavailable.", "model": HealthUnavailableResponse},
    },
)
def get_health() -> HealthSuccessResponse | JSONResponse:
    """Return health status including database connectivity."""
    if not check_database_connectivity():
        return _unavailable(
            HealthUnavailableResponse(
                message=_UNAVAILABLE_MESSAGE,
                error=_UNAVAILABLE_ERROR,
                data=HealthData(status="unavailable", database="unavailable"),
            ).model_dump()
        )
    return HealthSuccessResponse(
        message="Service is healthy.",
        data=HealthData(status="ok", database="connected"),
    )


@router.get(
    "/health/live",
    response_model=ProbeResponse,
    summary="Liveness probe",
    description="200 while the process can serve HTTP. Does not touch the database.",
)
def get_liveness() -> ProbeResponse:
    """Process is up."""
    return ProbeResponse(success=True, message="Service is alive.", data=ProbeData(status="ok"))


@router.get(
    "/health/ready",
    response_model=ProbeResponse,
    summary="Readiness probe",
    description="200 when the database accepts queries; 503 otherwise.",
    responses={503: {"description": "Database unavailable.", "model": ProbeResponse}},
)
def get_readiness() -> ProbeResponse | JSONResponse:
    """Ready to serve traffic only when the database is reachable."""
    if not check_database_connectivity():
        return _unavailable(
            ProbeResponse(
                success=False,
                message=_UNAVAILABLE_MESSAGE,
                error=_UNAVAILABLE_ERROR,
                data=ProbeData(status="unavailable", database="unavailable"),
            ).model_dump()
        )
    return ProbeResponse(
        success=True,
        message="Service is ready.",
        data=ProbeData(status="ok", database="connected"),
    )
