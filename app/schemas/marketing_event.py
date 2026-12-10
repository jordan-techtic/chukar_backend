"""Marketing event API schemas."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any, Self

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.schemas.pagination import PaginationMeta
from app.utils.datetime_parse import parse_iso8601_datetime


class MarketingEventCreateRequest(BaseModel):
    """Create marketing event payload."""

    model_config = {
        "json_schema_extra": {
            "example": {
                "title": "Great Prosser Balloon Rally",
                "start_date": "2023-09-01T00:00:00Z",
                "end_date": "2023-09-30T00:00:00Z",
                "description": "Annual hot air balloon rally coverage.",
                "campaign_code": "C3-M9-Y26",
                "cost": 12500.5,
                "email": "events@example.com",
                "address": "123 Main St, Prosser, WA",
                "link": "https://example.com/events/balloon-rally",
            }
        }
    }

    title: str = Field(..., min_length=1, max_length=255)
    start_date: str = Field(..., description="ISO 8601 start datetime.")
    end_date: str = Field(..., description="ISO 8601 end datetime.")
    description: str | None = Field(default=None, max_length=1000)
    campaign_code: str | None = Field(default=None, max_length=50)
    cost: Decimal | None = Field(default=None, gt=0, description="Optional positive cost.")
    email: EmailStr | None = Field(default=None, description="Contact email for the event.")
    address: str | None = Field(default=None, max_length=500)
    link: str | None = Field(default=None, max_length=2048)

    @field_validator("title", "start_date", "end_date", "description", "campaign_code", mode="before")
    @classmethod
    def trim_strings(cls, value: Any) -> Any:
        """Trim string fields."""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("start_date", "end_date")
    @classmethod
    def validate_iso_dates(cls, value: str) -> str:
        """Validate ISO 8601 date strings."""
        parse_iso8601_datetime(value)
        return value

    @model_validator(mode="after")
    def end_after_start(self) -> Self:
        """Ensure end_date is not before start_date."""
        start = parse_iso8601_datetime(self.start_date)
        end = parse_iso8601_datetime(self.end_date)
        if end < start:
            raise ValueError("end_date must be on or after start_date")
        return self


class MarketingEventUpdateRequest(BaseModel):
    """Partial update for a marketing event."""

    title: str | None = Field(default=None, min_length=1, max_length=255)
    start_date: str | None = Field(default=None, description="ISO 8601 start datetime.")
    end_date: str | None = Field(default=None, description="ISO 8601 end datetime.")
    description: str | None = Field(default=None, max_length=1000)
    campaign_code: str | None = Field(default=None, max_length=50)
    cost: Decimal | None = Field(default=None, gt=0)
    email: EmailStr | None = None
    address: str | None = Field(default=None, max_length=500)
    link: str | None = Field(default=None, max_length=2048)

    @field_validator(
        "title",
        "start_date",
        "end_date",
        "description",
        "campaign_code",
        mode="before",
    )
    @classmethod
    def trim_optional(cls, value: Any) -> Any:
        """Trim optional fields."""
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @field_validator("start_date", "end_date")
    @classmethod
    def validate_optional_iso(cls, value: str | None) -> str | None:
        """Validate optional ISO datetimes."""
        if value is None:
            return None
        parse_iso8601_datetime(value)
        return value

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> Self:
        """Require at least one updatable field."""
        if all(
            value is None
            for value in (
                self.title,
                self.start_date,
                self.end_date,
                self.description,
                self.campaign_code,
                self.cost,
                self.email,
                self.address,
                self.link,
            )
        ):
            raise ValueError("At least one field must be provided to update an event")
        return self


class MarketingEventResponse(BaseModel):
    """Marketing event representation."""

    id: uuid.UUID
    title: str
    start_date: str
    end_date: str
    description: str | None = None
    campaign_code: str | None = None
    cost: float | None = None
    email: str | None = None
    address: str | None = None
    link: str | None = None


class MarketingEventListData(BaseModel):
    """Paginated marketing events."""

    events: list[MarketingEventResponse]
    items: list[MarketingEventResponse]
    total: int
    total_count: int
    page: int
    limit: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def build(cls, events: list[MarketingEventResponse], meta: PaginationMeta) -> MarketingEventListData:
        """Build list payload."""
        return cls(
            events=events,
            items=events,
            total=meta.total,
            total_count=meta.total_count,
            page=meta.page,
            limit=meta.limit,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_previous=meta.has_previous,
        )


class MarketingEventCreateSuccessResponse(BaseModel):
    success: bool = True
    message: str = "Marketing event created successfully."
    data: MarketingEventResponse


class MarketingEventUpdateSuccessResponse(BaseModel):
    success: bool = True
    message: str = "Marketing event updated successfully."
    data: MarketingEventResponse


class MarketingEventDetailSuccessResponse(BaseModel):
    success: bool = True
    message: str = "Marketing event retrieved successfully."
    data: MarketingEventResponse


class MarketingEventListSuccessResponse(BaseModel):
    success: bool = True
    message: str = "Marketing events retrieved successfully."
    data: MarketingEventListData