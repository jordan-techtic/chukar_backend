"""Marketing activity API schemas."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.activity import Activity
from app.schemas.common import ApiSuccessResponse
from app.schemas.frontend_compat import FrontendUiFields
from app.schemas.pagination import PageMeta
from app.utils.date_range import validate_date_range_format
from app.utils.datetime_parse import format_iso_datetime

ALLOWED_ACTIVITY_TYPES: frozenset[str] = frozenset(
    {
        "Blog",
        "Event",
        "Offers and Campaigns",
        "Stories and Sends",
        "Seasonal Priorities",
    }
)

MANAGE_ACTIVITY_TYPES: frozenset[str] = frozenset(
    {
        "Blog post",
        "Email send",
        "SMS send",
        "Social post",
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
                    "title": "Great Prosser Balloon Rally",
                    "date": "2023-09-01T00:00:00Z",
                    "description": "A fun balloon rally event.",
                },
                {
                    "name": "Great Prosser Balloon Rally",
                    "date_range": "Sep 1 - 30",
                    "description": "A fun balloon rally event.",
                },
                {
                    "campaign_code": "C3-M9-Y26",
                    "title": "Autumn Email Push",
                    "description": "Seasonal sends.",
                },
                {
                    "activity_name": "Activity Name",
                    "activity_type": "Blog",
                    "description": "Describe key objectives, milestones and channels...",
                    "end_date": "2023-12-31",
                    "full_name": "Jane Doe",
                },
                {
                    "activity_name": "Q4 Newsletter",
                    "activity_type": "Email send",
                    "notes": "Send email to subscribers",
                },
            ]
        },
    )

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Annual calendar activity title.",
        examples=["Great Prosser Balloon Rally"],
    )
    date: str | None = Field(
        default=None,
        description="Activity date in ISO 8601 format (annual calendar contract).",
        examples=["2023-09-01T00:00:00Z"],
    )
    campaign_code: str | None = Field(
        default=None,
        min_length=1,
        max_length=50,
        description="Unique campaign code (required for campaign contract).",
        examples=["C3-M9-Y26"],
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
    notes: str | None = Field(
        default=None,
        max_length=2000,
        description="Optional notes for manage-activity screen (Email subject or audience notes).",
        examples=["Send email to subscribers"],
    )

    @field_validator(
        "name",
        "title",
        "activity_name",
        "event_title",
        "event_subtitle",
        "date_range",
        "campaign_code",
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
        if self.is_campaign_contract():
            if not self.title:
                raise ValueError("title is required.")
            if not self.campaign_code:
                raise ValueError("campaign_code is required.")
            if self.description is None:
                object.__setattr__(self, "description", "")
            if not self.activity_type:
                object.__setattr__(self, "activity_type", "Event")
            object.__setattr__(self, "activity_name", self.title[:120])
            object.__setattr__(self, "event_title", self.title[:100])
            if self.event_subtitle is None:
                object.__setattr__(self, "event_subtitle", "")
            return self

        if self.is_annual_date_contract():
            if not self.title:
                raise ValueError("title is required.")
            if not self.date:
                raise ValueError("date is required.")
            if self.description is None:
                object.__setattr__(self, "description", "")
            if not self.activity_type:
                object.__setattr__(self, "activity_type", "Event")
            object.__setattr__(self, "activity_name", self.title[:120])
            object.__setattr__(self, "event_title", self.title[:100])
            if self.event_subtitle is None:
                object.__setattr__(self, "event_subtitle", "")
            return self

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

        if self.is_manage_activity_contract():
            if not self.activity_name:
                raise ValueError("activity_name is required.")
            if not self.activity_type:
                raise ValueError("activity_type is required.")
            notes_value = self.notes if self.notes is not None else ""
            object.__setattr__(self, "notes", notes_value)
            object.__setattr__(self, "description", notes_value)
            object.__setattr__(self, "event_title", self.activity_name[:100])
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

    def is_annual_date_contract(self) -> bool:
        """True when the annual calendar title/date contract is used."""
        return self.date is not None and self.date_range is None and self.end_date is None

    def is_campaign_contract(self) -> bool:
        """True when creating a campaign-scoped marketing activity."""
        return (
            self.campaign_code is not None
            and self.date_range is None
            and self.end_date is None
            and self.date is None
        )

    def is_manage_activity_contract(self) -> bool:
        """True for manage-activity screen create payload."""
        return (
            self.activity_name is not None
            and self.activity_type is not None
            and self.end_date is None
            and self.date_range is None
            and self.date is None
            and self.campaign_code is None
            and self.title is None
            and self.name is None
        )


class ActivityUpdateRequest(BaseModel):
    """PUT /marketing-team-member/activities/{id} body."""

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "examples": [
                {
                    "activity_name": "Q4 Newsletter",
                    "activity_type": "Email send",
                    "notes": "Updated audience notes",
                },
                {
                    "name": "Great Prosser Balloon Rally",
                    "date_range": "Sep 14 - 30",
                    "description": "Updated",
                },
            ]
        },
    )

    activity_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=120,
        description="Updated activity name (manage-activity contract).",
        examples=["Q4 Newsletter"],
    )
    activity_type: str | None = Field(
        default=None,
        min_length=1,
        max_length=64,
        description="Updated activity type (manage-activity contract).",
        examples=["Email send"],
    )
    notes: str | None = Field(
        default=None,
        max_length=2000,
        description="Updated notes (manage-activity contract).",
        examples=["Updated audience notes"],
    )
    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=120,
        description="Updated activity name (monthly calendar contract).",
        examples=["Great Prosser Balloon Rally"],
    )
    date_range: str | None = Field(
        default=None,
        min_length=1,
        max_length=120,
        description="Updated display date range (monthly calendar contract).",
        examples=["Sep 14 - 30"],
    )
    description: str | None = Field(
        default=None,
        max_length=500,
        description="Optional updated description (monthly calendar contract).",
    )

    @field_validator(
        "activity_name",
        "activity_type",
        "name",
        "date_range",
        mode="before",
    )
    @classmethod
    def strip_fields(cls, value: object) -> object:
        """Trim inputs."""
        if isinstance(value, str):
            return value.strip()
        return value

    @model_validator(mode="after")
    def validate_contract(self) -> Self:
        """Require either manage-activity or monthly-calendar update fields."""
        if self.is_calendar_update():
            if not self.name:
                raise ValueError("name is required.")
            if not self.date_range:
                raise ValueError("date_range is required.")
            try:
                validate_date_range_format(self.date_range)
            except ValueError as exc:
                raise ValueError(str(exc)) from exc
            return self

        if self.activity_name is not None:
            if not self.activity_type:
                raise ValueError("activity_type is required.")
            return self

        raise ValueError(
            "Provide manage-activity fields (activity_name, activity_type) "
            "or calendar fields (name, date_range).",
        )

    def is_calendar_update(self) -> bool:
        """True when updating via monthly calendar contract."""
        return self.name is not None or self.date_range is not None

    def is_manage_update(self) -> bool:
        """True when updating via manage-activity contract."""
        return self.activity_name is not None and not self.is_calendar_update()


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


class ActivityData(FrontendUiFields):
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
    title: str = Field(..., description="Alias of event_title for calendar UI.")
    date: str | None = Field(
        default=None,
        description="Scheduled activity date in ISO 8601 when available.",
        examples=["2023-09-01T00:00:00Z"],
    )
    campaign_code: str | None = Field(
        default=None,
        description="Unique campaign code when set.",
        examples=["C3-M9-Y26"],
    )
    notes: str = Field(
        ...,
        description="Activity notes (manage-activity table).",
        examples=["Send email to subscribers"],
    )
    status: Literal["active", "inactive"] = Field(
        ...,
        description="Activity status.",
        examples=["active"],
    )
    created_date: str = Field(
        ...,
        description="Activity created timestamp (ISO 8601 UTC).",
        examples=["2023-09-10T00:00:00Z"],
    )

    @classmethod
    def from_activity(cls, activity: Activity) -> Self:
        """Map ORM entity to response DTO."""
        scheduled = activity.scheduled_date or activity.end_date
        date_value = f"{scheduled.isoformat()}T00:00:00Z"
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
            title=activity.event_title,
            date=date_value,
            campaign_code=activity.campaign_code,
            notes=activity.description,
            status="active" if activity.is_active else "inactive",
            created_date=format_iso_datetime(activity.created_at),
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


class ActivityDetailSuccessResponse(ApiSuccessResponse[ActivityData]):
    """200 response for a single activity."""