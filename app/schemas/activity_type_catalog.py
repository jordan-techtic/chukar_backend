"""Activity type catalog API schemas."""

from __future__ import annotations

import re
import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

_HEX_COLOR_RE = re.compile(r"^#([0-9A-Fa-f]{6})$")


class ActivityTypeCreateRequest(BaseModel):
    """Create activity type payload from the Create-Activity-Type modal."""

    model_config = ConfigDict(extra="ignore", json_schema_extra={
        "example": {
            "activity_name": "Email Campaign",
            "description": "Monthly newsletter to subscribers.",
            "email_subject_or_audience_notes": "Audience: Subscribers",
            "color": "#FF5733",
            "category": "Email",
            "unrecognized_hex_input": "string",
        }
    })

    activity_name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Unique activity type name (1–255 characters).",
        examples=["Email Campaign"],
    )
    description: str | None = Field(
        default=None,
        max_length=500,
        description="Optional description (max 500 characters).",
        examples=["Monthly newsletter to subscribers."],
    )
    email_subject_or_audience_notes: str | None = Field(
        default=None,
        description="Optional email subject or audience notes (max 255 characters).",
        examples=["Audience: Subscribers"],
    )
    color: str = Field(
        ...,
        description="Display color as hex (#RRGGBB).",
        examples=["#FF5733"],
    )
    category: str | None = Field(
        default=None,
        max_length=100,
        description="Optional category label (max 100 characters).",
        examples=["Email"],
    )
    unrecognized_hex_input: str | None = Field(
        default=None,
        description="Figma hex-input passthrough; accepted and ignored for persistence.",
    )

    @field_validator("activity_name", "description", "category", mode="before")
    @classmethod
    def strip_optional_strings(cls, value: Any) -> Any:
        """Trim string fields before validation."""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("email_subject_or_audience_notes", mode="before")
    @classmethod
    def strip_email_notes(cls, value: Any) -> Any:
        """Trim email subject/audience notes without enforcing max length (400 in service)."""
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @field_validator("color")
    @classmethod
    def validate_hex_color(cls, value: str) -> str:
        """Normalize and validate hex color format."""
        normalized = value.strip()
        if not normalized.startswith("#"):
            normalized = f"#{normalized}"
        if not _HEX_COLOR_RE.match(normalized):
            raise ValueError("color must be a valid hex color in #RRGGBB format")
        return normalized.upper()


class ActivityTypeResponse(BaseModel):
    """Single activity type representation."""

    id: uuid.UUID = Field(description="Activity type UUID.")
    activity_name: str = Field(description="Unique activity type name.")
    description: str | None = Field(default=None, description="Optional description.")
    email_subject_or_audience_notes: str | None = Field(
        default=None,
        description="Email subject or audience notes.",
    )
    color: str = Field(description="Hex color (#RRGGBB).")
    category: str | None = Field(default=None, description="Optional category label.")
    name: str = Field(description="Alias of activity_name for UI components.")

    @classmethod
    def from_entity(
        cls,
        *,
        entity_id: uuid.UUID,
        activity_name: str,
        description: str | None,
        email_subject_or_audience_notes: str | None,
        color: str,
        category: str | None,
    ) -> ActivityTypeResponse:
        """Build a response from primitive values."""
        return cls(
            id=entity_id,
            activity_name=activity_name,
            description=description,
            email_subject_or_audience_notes=email_subject_or_audience_notes,
            color=color,
            category=category,
            name=activity_name,
        )


class ActivityTypeCreateSuccessResponse(BaseModel):
    """201 response for activity type creation."""

    success: bool = Field(default=True, description="True when the request succeeded.")
    message: str = Field(
        default="Activity type created successfully.",
        description="Human-readable success message.",
    )
    data: ActivityTypeResponse = Field(description="Created activity type.")