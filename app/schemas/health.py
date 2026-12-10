"""Health check response schemas."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class HealthSuccessResponse(BaseModel):
    """Standard success envelope for health/readiness probes."""

    success: bool = Field(default=True, description="True when the probe handler completed.")
    message: str = Field(description="Human-readable health message.")
    data: dict[str, Any] = Field(description="Probe-specific payload (e.g. database connectivity).")

    model_config = {
        "json_schema_extra": {
            "example": {
                "success": True,
                "message": "Service is healthy.",
                "data": {"database": True},
            }
        }
    }