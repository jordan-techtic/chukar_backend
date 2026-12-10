"""Manage-activity API schemas."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.marketing_activity_types import ALLOWED_MARKETING_ACTIVITY_TYPES
from app.schemas.pagination import PaginationMeta


def _validate_activity_type(value: str) -> str:
    if value not in ALLOWED_MARKETING_ACTIVITY_TYPES:
        allowed = ", ".join(sorted(ALLOWED_MARKETING_ACTIVITY_TYPES))
        raise ValueError(f"activity_type must be one of: {allowed}")
    return value


class MarketingActivityCreateRequest(BaseModel):
    """Create marketing activity."""

    model_config = {
        "json_schema_extra": {
            "example": {
                "activity_name": "September Newsletter",
                "activity_type": "Email send",
                "notes": "Send email to subscribers",
                "email": "marketing@example.com",
                "campaign_code": "C3-M9-Y26",
            }
        }
    }

    activity_name: str = Field(..., min_length=1, max_length=120, description="Unique activity name.")
    activity_type: str = Field(..., description="One of Blog post, Email send, SMS send, Social post.")
    notes: str | None = Field(default=None, description="Optional activity notes.")
    email: EmailStr | None = Field(
        default=None,
        description="Notification email (required when activity_type is Email send).",
    )
    campaign_code: str | None = Field(default=None, max_length=50, description="Optional unique campaign code.")

    @field_validator("activity_name", "activity_type", "notes", "campaign_code", mode="before")
    @classmethod
    def trim_strings(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("activity_type")
    @classmethod
    def validate_type(cls, value: str) -> str:
        return _validate_activity_type(value)

    @field_validator("notes", mode="before")
    @classmethod
    def empty_notes_to_none(cls, value: Any) -> Any:
        if isinstance(value, str) and not value.strip():
            return None
        return value


class MarketingActivityUpdateRequest(BaseModel):
    """Full activity update (manage-activity form)."""

    activity_name: str = Field(..., min_length=1, max_length=120)
    activity_type: str = Field(...)
    notes: str | None = Field(default=None)
    email: EmailStr | None = None
    campaign_code: str | None = Field(default=None, max_length=50)

    @field_validator("activity_name", "activity_type", "notes", "campaign_code", mode="before")
    @classmethod
    def trim_strings(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("activity_type")
    @classmethod
    def validate_type(cls, value: str) -> str:
        return _validate_activity_type(value)


class MarketingActivityResponse(BaseModel):
    """Activity row for manage-activity table."""

    id: uuid.UUID
    activity_name: str
    activity_type: str
    notes: str | None = None
    campaign_code: str | None = None
    status: str = Field(description="active or inactive.")
    created_date: str = Field(description="ISO 8601 UTC created timestamp.")
    name: str = Field(description="UI alias of activity_name.")
    title: str = Field(description="UI alias of activity_name.")
    description: str | None = Field(default=None, description="Alias of notes.")
    email: str | None = None
    link: str | None = None
    address: str | None = None


class MarketingActivityListData(BaseModel):
    activities: list[MarketingActivityResponse]
    items: list[MarketingActivityResponse]
    total: int
    total_count: int
    page: int
    limit: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def build(
        cls,
        activities: list[MarketingActivityResponse],
        meta: PaginationMeta,
    ) -> MarketingActivityListData:
        return cls(
            activities=activities,
            items=activities,
            total=meta.total,
            total_count=meta.total_count,
            page=meta.page,
            limit=meta.limit,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_previous=meta.has_previous,
        )


class MarketingActivityCreateSuccessResponse(BaseModel):
    success: bool = True
    message: str = "Activity created successfully."
    data: MarketingActivityResponse


class MarketingActivityUpdateSuccessResponse(BaseModel):
    success: bool = True
    message: str = "Activity updated successfully."
    data: MarketingActivityResponse


class MarketingActivityDetailSuccessResponse(BaseModel):
    success: bool = True
    message: str = "Activity retrieved successfully."
    data: MarketingActivityResponse


class MarketingActivityListSuccessResponse(BaseModel):
    success: bool = True
    message: str = "Activities retrieved successfully."
    data: MarketingActivityListData