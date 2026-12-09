"""Health endpoint response schemas."""

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import ApiSuccessResponse


class LivenessHealthData(BaseModel):
    """Root liveness probe payload (no database check)."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "ok",
                "storage_configured": True,
                "monitoring_enabled": False,
            }
        }
    )

    status: str = Field(..., description="Overall service status.", examples=["ok"])
    storage_configured: bool = Field(..., description="Whether S3 object storage is configured.")
    monitoring_enabled: bool = Field(..., description="Whether Prometheus /metrics is enabled.")


class LivenessHealthSuccessResponse(ApiSuccessResponse[LivenessHealthData]):
    """Success envelope for root /health."""


class HealthResponseData(BaseModel):
    """Health probe payload."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "ok",
                "database": "connected",
                "storage_configured": False,
                "monitoring_enabled": False,
                "secret_manager_type": "env",
                "secrets_manager_reachable": True,
            }
        }
    )

    status: str = Field(..., description="Overall service status.", examples=["ok"])
    database: str = Field(..., description="Database connectivity status.", examples=["connected"])
    storage_configured: bool = Field(..., description="Whether S3 object storage is configured.")
    monitoring_enabled: bool = Field(..., description="Whether Prometheus metrics are enabled.")
    secret_manager_type: str = Field(
        ...,
        description="Secrets backend: env, aws_secrets_manager, or vault.",
        examples=["env"],
    )
    secrets_manager_reachable: bool = Field(
        ...,
        description="Whether the configured secrets provider responded successfully.",
    )


class HealthSuccessResponse(ApiSuccessResponse[HealthResponseData]):
    """Success envelope for health checks."""