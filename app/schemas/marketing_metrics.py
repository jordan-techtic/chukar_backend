"""Marketing metrics API schemas."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ApiSuccessResponse


class EmailPerformanceQuery(BaseModel):
    """Query parameters for email performance metrics."""

    year: int | None = Field(
        default=None,
        ge=2000,
        le=2100,
        description="Calendar year (defaults to current year).",
        examples=[2023],
    )
    campaign_code: str | None = Field(
        default=None,
        max_length=50,
        description="Optional campaign code filter.",
        examples=["C3-M9-Y26"],
    )

    @field_validator("campaign_code", mode="before")
    @classmethod
    def strip_campaign_code(cls, value: object) -> object:
        """Trim campaign code."""
        if isinstance(value, str):
            return value.strip()
        return value

    def resolved_year(self) -> int:
        """Return explicit year or the current calendar year."""
        if self.year is not None:
            return self.year
        return datetime.utcnow().year


class AudienceBreakdownQuery(BaseModel):
    """Query parameters for audience breakdown."""

    campaign_code: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Campaign code to load audience metrics for.",
        examples=["C3-M9-Y26"],
    )

    @field_validator("campaign_code", mode="before")
    @classmethod
    def strip_campaign_code(cls, value: object) -> object:
        """Trim campaign code."""
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                raise ValueError("campaign_code is required.")
            return stripped
        return value


class EmailPerformanceData(BaseModel):
    """Email performance metrics payload."""

    opens: int = Field(..., ge=0, description="Total email opens.", examples=[1250])
    clicks: int = Field(..., ge=0, description="Total email clicks.", examples=[340])
    conversions: int = Field(..., ge=0, description="Total conversions.", examples=[42])
    revenue: str = Field(
        ...,
        description="Attributed revenue as a decimal string.",
        examples=["15230.75"],
    )


class AudienceBreakdownData(BaseModel):
    """Audience breakdown metrics payload."""

    total_recipients: int = Field(..., ge=0, description="Total recipients.")
    bounced: int = Field(..., ge=0, description="Bounced recipients.")
    unsubscribed: int = Field(..., ge=0, description="Unsubscribed recipients.")


class EmailPerformanceSuccessResponse(ApiSuccessResponse[EmailPerformanceData]):
    """200 response for email performance metrics."""


class AudienceBreakdownSuccessResponse(ApiSuccessResponse[AudienceBreakdownData]):
    """200 response for audience breakdown metrics."""