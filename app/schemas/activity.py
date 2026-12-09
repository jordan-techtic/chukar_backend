"""Marketing activity API schemas."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.activity import Activity
from app.schemas.common import ApiSuccessResponse
from app.schemas.pagination import PageMeta
from app.utils.date_range import validate_date_range_format

ALLOWED_ACTIVITY_TYPES: frozenset[str] = frozenset(
    {
        "Blog",
        "Event",
        "Offers and Campaigns",
        "Stories and Sends",
        "Seasonal Priorities",
    }
)

ALLOWED_ACTIVITY_SORT_FIELDS: frozenset[str] = frozenset(
    {"name", "date_range", "end_date", "created_at"},
)


class ActivityCreateRequest(BaseModel):
    """POST /marketing-team-member/activities body (popup + monthly calendar)."""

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
                    "activity_name": "Activity Name",
                    "activity_type": "Blog",
                    "description": "Describe key objectives, milestones and channels...",
                    "end_date": "2023-12-31",
                    "full_name": "Jane Doe",
                },
            ]
        },
    )

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=120,
        description="Calendar activity name (monthly profile menu contract).",
        examples=["Great Prosser Balloon Rally"],
    )
    date_range: str | None = Field(
        default=None,
        min_length=1,
        max_length=120,
        description="Display date range label (e.g. Sep 1 - 30).",
        examples=["Sep 1 - 30"],
    )
    activity_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=120,
        description="Display name (create-activity-popup contract).",
        examples=["Activity Name"],
    )
    activity_type: str | None = Field(
        default=None,
        min_length=1,
        max_length=64,
        description=(
            "Type of activity. Allowed values: Blog, Event, Offers and Campaigns, "
            "Stories and Sends, Seasonal Priorities."
        ),
        examples=["Blog"],
    )
    description: str | None = Field(
        default=None,
        max_length=500,
        description="Activity description.",
        examples=["Describe key objectives, milestones and channels..."],
    )
    end_date: str | None = Field(
        default=None,
        description="Activity end date in ISO 8601 calendar format (YYYY-MM-DD).",
        examples=["2023-12-31"],
    )
    full_name: str | None = Field(
        default=None,
        max_length=200,
        description="Optional submitter name from the Figma form (not stored).",
        examples=["Jane Doe"],
    )
    event_title: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
        description="Calendar event title; defaults to activity_name when omitted.",
        examples=["Activity Name"],
    )
    event_subtitle: str | None = Field(
        default=None,
        max_length=100,
        description="Optional subtitle shown with the event title.",
        examples=["Q4 launch"],
    )

    @field_validator(
        "name",
        "activity_name",
        "event_title",
        "event_subtitle",
        "date_range",
        mode="before",
    )
    @classmethod
    def strip_strings(cls, value: object) -> object:
        """Trim string inputs."""
        if isinstance(value, str):
            return value.strip()
        return value

    @model_validator(mode="after")
    def normalize_contract(self) -> Self:
        """Normalize popup vs monthly-calendar request shapes."""
        if self.is_calendar_contract():
            if not self.name:
                raise ValueError("name is required.")
            if not self.date_range:
                raise ValueError("date_range is required.")
            try:
                validate_date_range_format(self.date_range)
            except ValueError as exc:
                raise ValueError(str(exc)) from exc
            object.__setattr__(self, "activity_name", self.name)
            if self.description is None:
                object.__setattr__(self, "description", "")
            if not self.activity_type:
                object.__setattr__(self, "activity_type", "Event")
            if not self.event_title:
                object.__setattr__(self, "event_title", self.name)
            if self.event_subtitle is None:
                object.__setattr__(self, "event_subtitle", "")
            return self

        if not self.activity_name:
            raise ValueError("activity_name is required.")
        if not self.activity_type:
            raise ValueError("activity_type is required.")
        if not self.description:
            raise ValueError("description is required.")
        if not self.end_date:
            raise ValueError("end_date is required.")
        if not self.event_title:
            object.__setattr__(self, "event_title", self.activity_name)
        if self.event_subtitle is None:
            object.__setattr__(self, "event_subtitle", "")
        return self

    def is_calendar_contract(self) -> bool:
        """True when the monthly-calendar name/date_range contract is used."""
        return self.date_range is not None


class ActivityUpdateRequest(BaseModel):
    """PUT /marketing-team-member/activities/{id} body."""

    model_config = ConfigDict(extra="ignore")

    name: str = Field(
        ...,
        min_length=1,
        max_length=120,
        description="Updated activity name.",
        examples=["Great Prosser Balloon Rally"],
    )
    date_range: str = Field(
        ...,
        min_length=1,
        max_length=120,
        description="Updated display date range.",
        examples=["Sep 14 - 30"],
    )
    description: str | None = Field(
        default=None,
        max_length=500,
        description="Optional updated description.",
    )

    @field_validator("name", "date_range", mode="before")
    @classmethod
    def strip_fields(cls, value: object) -> object:
        """Trim inputs."""
        if isinstance(value, str):
            return value.strip()
        return value

    @model_validator(mode="after")
    def validate_date_range(self) -> Self:
        """Validate date_range format."""
        try:
            validate_date_range_format(self.date_range)
        except ValueError as exc:
            raise ValueError(str(exc)) from exc
        return self


class ActivityListQuery(BaseModel):
    """Query parameters for listing activities."""

    search: str | None = Field(default=None, description="Search name, date range, or description.")
    page: int = Field(default=1, ge=1, description="Page number (1-based).")
    limit: int = Field(default=20, ge=1, le=100, description="Page size (max 100).")
    sort: Literal["name", "date_range", "end_date", "created_at"] = Field(
        default="created_at",
        description="Sort field (allow-listed).",
    )

    @property
    def offset(self) -> int:
        """SQL offset for the current page."""
        return (self.page - 1) * self.limit


class ActivityData(BaseModel):
    """Activity payload for clients."""

    id: str = Field(
        ...,
        description="Activity UUID.",
        examples=["550e8400-e29b-41d4-a716-446655440000"],
    )
    name: str = Field(
        ...,
        description="Activity display name.",
        examples=["Great Prosser Balloon Rally"],
    )
    date_range: str = Field(..., description="Display date range label.", examples=["Sep 1 - 30"])
    activity_name: str = Field(..., min_length=1, max_length=120)
    activity_type: str = Field(..., description="One of the allowed activity types.")
    description: str = Field(..., max_length=500)
    end_date: str = Field(..., description="End date YYYY-MM-DD.")
    event_title: str = Field(..., min_length=1, max_length=100)
    event_subtitle: str = Field(..., max_length=100)
    link: str | None = Field(default=None, description="Optional deep link for calendar UI.")
    profile: str | None = Field(default=None, description="Optional profile label for UI.")

    @classmethod
    def from_activity(cls, activity: Activity) -> Self:
        """Map ORM entity to response DTO."""
        return cls(
            id=str(activity.id),
            name=activity.activity_name,
            date_range=activity.date_range,
            activity_name=activity.activity_name,
            activity_type=activity.activity_type,
            description=activity.description,
            end_date=activity.end_date.isoformat(),
            event_title=activity.event_title,
            event_subtitle=activity.event_subtitle,
            link=None,
            profile=None,
        )


class ActivityListData(BaseModel):
    """Paginated activity list."""

    activities: list[ActivityData] = Field(..., description="Activities for the current page.")
    items: list[ActivityData] = Field(
        ...,
        description="Alias of activities for pagination clients.",
    )
    total_count: int = Field(..., description="Total activities matching the query.")
    page: int
    limit: int
    total: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def from_page(
        cls,
        activities: list[Activity],
        *,
        total: int,
        page: int,
        limit: int,
    ) -> Self:
        """Build list response with pagination metadata."""
        mapped = [ActivityData.from_activity(item) for item in activities]
        meta = PageMeta.from_total(total=total, page=page, limit=limit)
        return cls(
            activities=mapped,
            items=mapped,
            total_count=total,
            page=meta.page,
            limit=meta.limit,
            total=meta.total,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_previous=meta.has_previous,
        )


class ActivityCreateSuccessResponse(ApiSuccessResponse[ActivityData]):
    """201 response for activity creation."""


class ActivityUpdateSuccessResponse(ApiSuccessResponse[ActivityData]):
    """200 response for activity update."""


class ActivityListSuccessResponse(ApiSuccessResponse[ActivityListData]):
    """200 response for activity list."""