"""Advance calendar filter request and response schemas."""

import json
import uuid
from typing import Self

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.marketing_calendar_filter import MarketingCalendarFilter
from app.schemas.activity import ActivityListData
from app.schemas.common import ApiSuccessResponse
from app.schemas.frontend_compat import FrontendUiFields
from app.utils.datetime_parse import format_iso_datetime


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
    page: int = Field(
        default=1,
        ge=1,
        description="Results page (1-based). Does not affect the saved preset.",
    )
    limit: int = Field(
        default=20,
        ge=1,
        le=100,
        description="Results page size (max 100). Does not affect the saved preset.",
    )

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


def _deserialize_ids(raw: str) -> list[str]:
    try:
        values = json.loads(raw or "[]")
    except ValueError:
        return []
    return [str(value) for value in values] if isinstance(values, list) else []


class CalendarFilterPresetData(FrontendUiFields):
    """A saved filter preset (no results)."""

    id: str = Field(..., description="Saved filter preset UUID.")
    email: str = Field(..., description="Email send value associated with the filter.")
    is_active: bool = Field(default=True, description="Whether the preset is active.")
    activity_categories: list[str] = Field(
        default_factory=list,
        description="Category UUIDs saved in the preset.",
    )
    activity_types: list[str] = Field(
        default_factory=list,
        description="Activity type UUIDs saved in the preset.",
    )
    created_at: str | None = Field(default=None, description="Creation timestamp (ISO 8601 UTC).")

    @classmethod
    def from_preset(cls, preset: MarketingCalendarFilter) -> Self:
        """Map a stored preset."""
        return cls(
            id=str(preset.id),
            email=preset.email,
            is_active=preset.is_active,
            activity_categories=_deserialize_ids(preset.category_ids),
            activity_types=_deserialize_ids(preset.type_ids),
            created_at=format_iso_datetime(preset.created_at) if preset.created_at else None,
        )


class CalendarFilterResultData(CalendarFilterPresetData):
    """Preset plus the paginated activities matching it."""

    results: ActivityListData = Field(..., description="Paginated activities matching the filter.")
    created: bool = Field(
        default=True,
        description="True when this request saved a new preset (HTTP 201); False when the "
        "same preset already existed and was re-applied (HTTP 200).",
    )
    status: int = Field(
        default=200,
        description="Mirrors the HTTP status of this response (201 new preset, 200 otherwise).",
        examples=[200],
    )

    @classmethod
    def build(
        cls,
        *,
        preset: MarketingCalendarFilter,
        results: ActivityListData,
        created: bool,
        status: int,
    ) -> Self:
        """Construct filter result payload."""
        base = CalendarFilterPresetData.from_preset(preset)
        return cls(**base.model_dump(), results=results, created=created, status=status)


class CalendarFilterPresetListData(BaseModel):
    """The authenticated user's saved filter presets."""

    filters: list[CalendarFilterPresetData] = Field(..., description="Saved presets.")
    items: list[CalendarFilterPresetData] = Field(..., description="Alias of filters.")
    total_count: int = Field(..., description="Number of saved presets.")


class CalendarFilterResultsQuery(BaseModel):
    """Pagination for GET /filters/{id}/results."""

    page: int = Field(default=1, ge=1, description="Results page (1-based).")
    limit: int = Field(default=20, ge=1, le=100, description="Results page size (max 100).")

    @property
    def offset(self) -> int:
        """SQL offset."""
        return (self.page - 1) * self.limit


class CalendarFilterApplySuccessResponse(ApiSuccessResponse[CalendarFilterResultData]):
    """201 (new preset) or 200 (existing preset) response for filter application."""


class CalendarFilterPresetListSuccessResponse(ApiSuccessResponse[CalendarFilterPresetListData]):
    """200 response listing saved presets."""
