"""Advance calendar filter request and response schemas."""

import uuid
from typing import Self

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.activity import ActivityListData
from app.schemas.common import ApiSuccessResponse
from app.schemas.frontend_compat import FrontendUiFields


def _parse_uuid_list(values: object, *, field_name: str) -> list[uuid.UUID]:
    """Parse a list of UUID strings."""
    if not isinstance(values, list) or len(values) == 0:
        raise ValueError(f"{field_name} must be a non-empty array.")
    parsed: list[uuid.UUID] = []
    for item in values:
        try:
            parsed.append(uuid.UUID(str(item)))
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Each {field_name} entry must be a valid UUID.") from exc
    return parsed


class CalendarFilterApplyRequest(BaseModel):
    """POST /marketing-team-member/filters body."""

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "examples": [
                {
                    "activity_categories": [
                        "550e8400-e29b-41d4-a716-446655440001",
                        "550e8400-e29b-41d4-a716-446655440002",
                    ],
                    "activity_types": [
                        "660e8400-e29b-41d4-a716-446655440001",
                        "660e8400-e29b-41d4-a716-446655440002",
                    ],
                    "email": "user@example.com",
                    "page": 1,
                    "limit": 20,
                }
            ]
        },
    )

    activity_categories: list[uuid.UUID] = Field(
        ...,
        min_length=1,
        description="Category UUIDs to include in the filter.",
        examples=[["550e8400-e29b-41d4-a716-446655440001"]],
    )
    activity_types: list[uuid.UUID] = Field(
        ...,
        min_length=1,
        description="Activity type UUIDs to include in the filter.",
        examples=[["660e8400-e29b-41d4-a716-446655440001"]],
    )
    email: EmailStr = Field(
        ...,
        description="Email send contact for the filtered calendar view (Figma field).",
        examples=["user@example.com"],
    )
    page: int = Field(default=1, ge=1, description="Results page (1-based).")
    limit: int = Field(default=20, ge=1, le=100, description="Results page size (max 100).")

    @field_validator("activity_categories", mode="before")
    @classmethod
    def validate_category_ids(cls, value: object) -> list[uuid.UUID]:
        """Validate category UUID list."""
        return _parse_uuid_list(value, field_name="activity_categories")

    @field_validator("activity_types", mode="before")
    @classmethod
    def validate_type_ids(cls, value: object) -> list[uuid.UUID]:
        """Validate activity type UUID list."""
        return _parse_uuid_list(value, field_name="activity_types")

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        """Normalize email."""
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @property
    def offset(self) -> int:
        """SQL offset for paginated filter results."""
        return (self.page - 1) * self.limit


class CalendarFilterResultData(FrontendUiFields):
    """Filtered activities returned after applying advance filters."""

    id: str = Field(..., description="Saved filter preset UUID.")
    email: str = Field(..., description="Email send value associated with the filter.")
    is_active: bool = Field(default=True, description="Whether the preset is active.")
    results: ActivityListData = Field(..., description="Paginated activities matching the filter.")
    status: int = Field(
        default=200,
        description="Logical HTTP status for clients expecting 200 with filtered rows.",
        examples=[200],
    )

    @classmethod
    def build(
        cls,
        *,
        filter_id: uuid.UUID,
        email: str,
        results: ActivityListData,
    ) -> Self:
        """Construct filter result payload."""
        return cls(
            id=str(filter_id),
            email=email,
            is_active=True,
            results=results,
            status=200,
        )


class CalendarFilterApplySuccessResponse(ApiSuccessResponse[CalendarFilterResultData]):
    """201 response for successful filter application."""