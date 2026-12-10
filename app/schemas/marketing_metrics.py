"""Marketing analytics response schemas (annual calendar metrics)."""

from __future__ import annotations

from pydantic import BaseModel


class EmailPerformanceData(BaseModel):
    opens: int
    clicks: int
    conversions: int
    revenue: str


class EmailPerformanceSuccessResponse(BaseModel):
    success: bool = True
    message: str = "Email performance metrics retrieved successfully."
    data: EmailPerformanceData


class AudienceBreakdownData(BaseModel):
    total_recipients: int
    bounced: int
    unsubscribed: int


class AudienceBreakdownSuccessResponse(BaseModel):
    success: bool = True
    message: str = "Audience breakdown retrieved successfully."
    data: AudienceBreakdownData