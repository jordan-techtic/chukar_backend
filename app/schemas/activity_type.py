"""Activity type API schemas."""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.activity_type import ActivityType
from app.schemas.common import ApiSuccessResponse
from app.schemas.frontend_compat import FrontendUiFields
from app.utils.color import normalize_hex_color


class ActivityTypeCreateRequest(BaseModel):
    """POST /marketing-team-member/activity-types body."""

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "examples": [
                {
                    "activity_name": "Email Campaign",
                    "description": "Monthly newsletter to subscribers.",
                    "email_subject_or_audience_notes": "Audience: Subscribers",
                    "color": "#FF5733",
                    "category": "Email",
                    "unrecognized_hex_input": "ignored",
                }
            ]
        },
    )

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
        min_length=1,
        description="Hex color (#RGB or #RRGGBB).",
        examples=["#FF5733"],
    )
    category: str | None = Field(
        default=None,
        max_length=100,
        description="Optional category label (max 100 characters).",
        examples=["Email"],
    )

    @field_validator("activity_name", "color", mode="before")
    @classmethod
    def strip_required_strings(cls, value: object) -> object:
        """Trim required string fields."""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("description", "category", mode="before")
    @classmethod
    def normalize_optional_strings(cls, value: object) -> object | None:
        """Trim optional strings; blank becomes null."""
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @field_validator("email_subject_or_audience_notes", mode="before")
    @classmethod
    def strip_email_notes(cls, value: object) -> object | None:
        """Trim optional email notes without max-length (service returns 400)."""
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @field_validator("color")
    @classmethod
    def validate_color_format(cls, value: str) -> str:
        """Ensure color is a valid hex string."""
        return normalize_hex_color(value)


class ActivityTypeData(FrontendUiFields):
    """Activity type representation for API responses."""

    id: str = Field(..., description="Activity type UUID.")
    activity_name: str = Field(..., description="Display name.")
    name: str = Field(..., description="Alias of activity_name for UI bindings.")
    title: str = Field(..., description="Alias of activity_name for modal title column.")
    description: str | None = Field(default=None, description="Optional description.")
    email_subject_or_audience_notes: str | None = Field(
        default=None,
        description="Email subject or audience notes.",
    )
    color: str = Field(..., description="Hex color (#RRGGBB).")
    category: str | None = Field(default=None, description="Optional category label.")

    @classmethod
    def from_activity_type(cls, activity_type: ActivityType) -> Self:
        """Map ORM entity to response DTO."""
        return cls(
            id=str(activity_type.id),
            activity_name=activity_type.activity_name,
            name=activity_type.activity_name,
            title=activity_type.activity_name,
            description=activity_type.description,
            email_subject_or_audience_notes=activity_type.email_subject_or_audience_notes,
            color=activity_type.color,
            category=activity_type.category,
        )


class ActivityTypeCreateSuccessResponse(ApiSuccessResponse[ActivityTypeData]):
    """201 response for activity type creation."""