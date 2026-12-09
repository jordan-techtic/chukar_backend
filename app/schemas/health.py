"""Health check schemas."""

from pydantic import BaseModel, ConfigDict, Field


class HealthData(BaseModel):
    """Health probe details."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"status": "ok", "database": "connected"}],
        }
    )

    status: str = Field(..., description="Overall service status.", examples=["ok"])
    database: str = Field(
        ...,
        description="Database connectivity status.",
        examples=["connected", "unavailable"],
    )


class HealthSuccessResponse(BaseModel):
    """200 response for GET /api/v1/health."""

    success: bool = Field(True, description="Always true on success.")
    message: str = Field(..., description="Health check message.", examples=["Service is healthy."])
    data: HealthData