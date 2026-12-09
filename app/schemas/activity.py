"""Activity API schemas."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.activity_types import ALLOWED_ACTIVITY_TYPES_LIST
from app.schemas.common import ApiSuccessResponse
from app.schemas.pagination import PaginationMeta


class ActivityCreateRequest(BaseModel):
    """
    Create activity payload.

    Supports monthly-calendar creates (`name`, `date_range`) or
    create-activity-popup creates (`activity_type`, `activity_name`, …).
    """

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "examples": [
                {
                    "name": "Great Prosser Balloon Rally",
                    "date_range": "Sep 1 - 30",
                    "description": "A fun balloon rally event.",
                },
                {
                    "activity_name": "Q4 Blog Launch",
                    "event_title": "Q4 Blog Launch",
                    "event_subtitle": "Content calendar",
                    "activity_type": "Blog",
                    "description": "Describe key objectives, milestones and channels.",
                    "end_date": "2026-12-31",
                    "full_name": "Jane Doe",
                },
            ]
        },
    )

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=120,
        description="Monthly calendar activity name (1–120 characters).",
        examples=["Great Prosser Balloon Rally"],
    )
    date_range: str | None = Field(
        default=None,
        min_length=3,
        max_length=120,
        description="Display date range label (e.g. Sep 1 - 30).",
        examples=["Sep 1 - 30"],
    )
    activity_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
        description="Popup activity name (1–100 characters).",
    )
    event_title: str | None = Field(default=None, min_length=1, max_length=100)
    event_subtitle: str | None = Field(default=None, min_length=1, max_length=100)
    activity_type: str | None = Field(
        default=None,
        description="Popup activity type.",
        json_schema_extra={"enum": ALLOWED_ACTIVITY_TYPES_LIST},
    )
    description: str | None = Field(
        default=None,
        max_length=500,
        description="Optional activity description (max 500 characters).",
    )
    end_date: str | None = Field(default=None, description="Popup end date (YYYY-MM-DD).")
    full_name: str | None = Field(default=None, description="Figma field; ignored.")

    @field_validator(
        "name",
        "date_range",
        "activity_name",
        "event_title",
        "event_subtitle",
        "description",
        mode="before",
    )
    @classmethod
    def strip_strings(cls, value: object) -> object:
        """Trim string fields."""
        if isinstance(value, str):
            return value.strip()
        return value

    @model_validator(mode="after")
    def validate_create_mode(self) -> "ActivityCreateRequest":
        """Require either monthly-calendar or popup field sets."""
        monthly = self.name is not None and self.date_range is not None
        popup = self.activity_type is not None
        if monthly and not popup:
            if not self.name:
                raise ValueError("name must not be empty.")
            return self
        if popup:
            missing = [
                field
                for field, value in (
                    ("activity_name", self.activity_name),
                    ("event_title", self.event_title),
                    ("event_subtitle", self.event_subtitle),
                    ("description", self.description),
                    ("end_date", self.end_date),
                )
                if not value
            ]
            if missing:
                raise ValueError(f"Popup create requires fields: {', '.join(missing)}.")
            return self
        raise ValueError(
            "Provide either monthly fields (name, date_range) or popup fields (activity_type, …)."
        )

    def is_popup_create(self) -> bool:
        """Return True when the payload is for create-activity-popup."""
        return self.activity_type is not None


class ActivityUpdateRequest(BaseModel):
    """Update monthly-calendar activity payload."""

    name: str = Field(..., min_length=1, max_length=120)
    date_range: str = Field(..., min_length=3, max_length=120)
    description: str | None = Field(default=None, max_length=500)

    @field_validator("name", "date_range", "description", mode="before")
    @classmethod
    def strip_strings(cls, value: object) -> object:
        """Trim string fields."""
        if isinstance(value, str):
            stripped = value.strip()
            return stripped if stripped or value == "" else stripped
        return value


class ActivityResponse(BaseModel):
    """Activity representation for calendar and popup clients."""

    id: str = Field(..., description="Activity UUID.")
    name: str
    date_range: str
    description: str | None = None
    activity_name: str | None = None
    event_title: str | None = None
    event_subtitle: str | None = None
    activity_type: str | None = None
    end_date: str | None = None


class ActivityListData(BaseModel):
    """Paginated activity list."""

    activities: list[ActivityResponse]
    items: list[ActivityResponse]
    total_count: int
    total: int
    page: int
    limit: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def from_page(cls, activities: list[ActivityResponse], pagination: PaginationMeta) -> "ActivityListData":
        """Build list payload."""
        return cls(
            activities=activities,
            items=activities,
            total_count=pagination.total_count,
            total=pagination.total,
            page=pagination.page,
            limit=pagination.limit,
            total_pages=pagination.total_pages,
            has_next=pagination.has_next,
            has_previous=pagination.has_previous,
        )


class ActivityCreateSuccessResponse(ApiSuccessResponse[ActivityResponse]):
    """201 response for activity creation."""


class ActivityUpdateSuccessResponse(ApiSuccessResponse[ActivityResponse]):
    """200 response for activity update."""


class ActivityListSuccessResponse(ApiSuccessResponse[ActivityListData]):
    """200 response for activity list."""


def parse_end_date(value: str) -> date:
    """
    Parse an ISO date string.

    Raises:
        ValueError: When the format is invalid.
    """
    return date.fromisoformat(value)