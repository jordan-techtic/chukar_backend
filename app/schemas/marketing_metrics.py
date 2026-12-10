"""Marketing analytics response schemas (annual calendar metrics)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class EmailPerformanceData(BaseModel):
    opens: int = Field(description="Total email opens for the selected year/campaign.")
    clicks: int = Field(description="Total link clicks.")
    conversions: int = Field(description="Attributed conversions.")
    revenue: str = Field(description="Attributed revenue as a display string (e.g. USD).")


class EmailPerformanceSuccessResponse(BaseModel):
    success: bool = Field(default=True, description="True when the request succeeded.")
    message: str = Field(
        default="Email performance metrics retrieved successfully.",
        description="Human-readable success message.",
    )
    data: EmailPerformanceData


class AudienceBreakdownData(BaseModel):
    total_recipients: int = Field(description="Total recipients in the campaign audience.")
    bounced: int = Field(description="Bounced recipient count.")
    unsubscribed: int = Field(description="Unsubscribed recipient count.")


class AudienceBreakdownSuccessResponse(BaseModel):
    success: bool = Field(default=True, description="True when the request succeeded.")
    message: str = Field(
        default="Audience breakdown retrieved successfully.",
        description="Human-readable success message.",
    )
    data: AudienceBreakdownData
