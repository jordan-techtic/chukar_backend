"""Health check schemas."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.frontend_compat import FrontendUiFields


class HealthData(FrontendUiFields):
    """Health probe details plus shared UI field placeholders (null on this route)."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "status": "ok",
                    "database": "connected",
                    "id": None,
                    "first_name": None,
                    "last_name": None,
                    "role": None,
                }
            ],
        }
    )

    status: str = Field(..., description="Overall service status.", examples=["ok"])
    database: str = Field(
        ...,
        description="Database connectivity status.",
        examples=["connected", "unavailable"],
    )
    id: str | None = Field(
        default=None,
        description="No user context on health; null placeholder for FE parsers.",
    )
    first_name: str | None = Field(default=None, description="Null on health probe.")
    last_name: str | None = Field(default=None, description="Null on health probe.")
    email: str | None = Field(default=None, description="Null on health probe.")
    role: str | None = Field(default=None, description="Null on health probe.")
    bio: str | None = Field(default=None, description="Null on health probe.")
    phone_number: str | None = Field(default=None, description="Null on health probe.")


class HealthSuccessResponse(BaseModel):
    """200 response for GET /api/v1/health."""

    success: bool = Field(True, description="Always true on success.")
    message: str = Field(..., description="Health check message.", examples=["Service is healthy."])
    error: Literal[None] = Field(
        default=None,
        description="Always null on success; matches marketing API envelope.",
    )
    data: HealthData

class HealthErrorDetail(BaseModel):
    """Error block returned when the service is not ready."""

    code: str = Field(..., examples=["SERVICE_UNAVAILABLE"])
    details: dict[str, str] | None = None


class HealthUnavailableResponse(BaseModel):
    """503 response for GET /api/v1/health and /api/v1/health/ready (same shape as 200)."""

    success: bool = Field(False, description="Always false when unavailable.")
    message: str = Field(..., examples=["Service unavailable: database is not reachable."])
    error: HealthErrorDetail
    data: HealthData


class ProbeData(BaseModel):
    """Minimal liveness/readiness payload."""

    status: str = Field(..., examples=["ok", "unavailable"])
    database: str | None = Field(
        default=None,
        description="Database status (readiness only).",
        examples=["connected", "unavailable"],
    )


class ProbeResponse(BaseModel):
    """Envelope for /api/v1/health/live and /api/v1/health/ready."""

    success: bool
    message: str
    error: HealthErrorDetail | None = None
    data: ProbeData
