"""Week calendar event API schemas."""

from decimal import Decimal
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.calendar_event import CalendarEvent
from app.schemas.common import ApiSuccessResponse
from app.schemas.pagination import PageMeta
from app.utils.date_bounds import (
    DateTimeBounds,
    parse_datetime_bounds,
    parse_end_bound,
    parse_start_bound,
    validate_bounds_order,
)
from app.utils.datetime_parse import format_iso_datetime, parse_iso_datetime
from app.utils.like import MAX_SEARCH_LENGTH

ALLOWED_EVENT_SORT_FIELDS: frozenset[str] = frozenset(
    {"start_date", "title", "created_at", "end_date"},
)


class EventCreateRequest(BaseModel):
    """POST /marketing-team-member/events body."""

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "examples": [
                {
                    "title": "Great Prosser Balloon Rally",
                    "start_date": "2023-09-01T00:00:00Z",
                    "end_date": "2023-09-01T23:59:59Z",
                    "description": "Annual hot air balloon festival",
                    "unrecognized_field": "ignored",
                }
            ]
        },
    )

    title: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Event title (1–255 characters).",
        examples=["Great Prosser Balloon Rally"],
    )
    start_date: str = Field(
        ...,
        description="Event start datetime in ISO 8601 format.",
        examples=["2023-09-01T00:00:00Z"],
    )
    end_date: str = Field(
        ...,
        description="Event end datetime in ISO 8601 format.",
        examples=["2023-09-01T23:59:59Z"],
    )
    description: str | None = Field(
        default=None,
        max_length=1000,
        description="Optional event description (max 1000 characters).",
        examples=["Annual hot air balloon festival"],
    )
    campaign_code: str | None = Field(
        default=None,
        max_length=50,
        description="Optional marketing campaign code.",
        examples=["C3-M9-Y26"],
    )
    cost: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=12,
        decimal_places=2,
        description="Optional positive event cost (max 12 digits, 2 decimal places).",
        examples=["1250.50"],
    )

    @field_validator("title", "campaign_code", mode="before")
    @classmethod
    def strip_title(cls, value: object) -> object:
        """Trim title."""
        if isinstance(value, str):
            return value.strip()
        return value

    @model_validator(mode="after")
    def validate_datetimes(self) -> Self:
        """Ensure ISO datetimes are valid and ordered."""
        try:
            start = parse_iso_datetime(self.start_date)
            end = parse_iso_datetime(self.end_date)
        except ValueError as exc:
            raise ValueError(
                "start_date and end_date must be valid ISO 8601 datetimes.",
            ) from exc
        if end < start:
            raise ValueError("end_date must be on or after start_date.")
        return self


class EventUpdateRequest(BaseModel):
    """PUT /marketing-team-member/events/{id} body."""

    model_config = ConfigDict(extra="ignore")

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Updated event title (1–255 characters).",
    )
    start_date: str | None = Field(
        default=None,
        description="Updated start datetime in ISO 8601 format.",
    )
    end_date: str | None = Field(
        default=None,
        description="Updated end datetime in ISO 8601 format.",
    )
    description: str | None = Field(
        default=None,
        max_length=1000,
        description="Updated optional description (max 1000 characters).",
    )
    campaign_code: str | None = Field(
        default=None,
        max_length=50,
        description="Updated optional campaign code.",
    )
    cost: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=12,
        decimal_places=2,
        description="Updated optional positive cost (max 12 digits, 2 decimal places).",
    )

    @field_validator("title", "campaign_code", mode="before")
    @classmethod
    def strip_title(cls, value: object) -> object:
        """Trim title when provided."""
        if isinstance(value, str):
            return value.strip()
        return value

    @model_validator(mode="after")
    def validate_datetimes(self) -> Self:
        """Validate optional datetime fields when provided."""
        if self.start_date:
            try:
                parse_iso_datetime(self.start_date)
            except ValueError as exc:
                raise ValueError("start_date must be a valid ISO 8601 datetime.") from exc
        if self.end_date:
            try:
                parse_iso_datetime(self.end_date)
            except ValueError as exc:
                raise ValueError("end_date must be a valid ISO 8601 datetime.") from exc
        if self.start_date and self.end_date:
            start = parse_iso_datetime(self.start_date)
            end = parse_iso_datetime(self.end_date)
            if end < start:
                raise ValueError("end_date must be on or after start_date.")
        return self


class EventListQuery(BaseModel):
    """Validated query parameters for listing calendar events."""

    start_date: str | None = Field(
        default=None,
        description="Filter events overlapping this range start (YYYY-MM-DD or ISO 8601).",
        examples=["2023-09-01T00:00:00Z"],
    )
    end_date: str | None = Field(
        default=None,
        description=(
            "Filter events overlapping this range end (YYYY-MM-DD or ISO 8601). A date-only "
            "value includes the whole day."
        ),
        examples=["2023-09-07T23:59:59Z"],
    )
    search: str | None = Field(
        default=None,
        max_length=MAX_SEARCH_LENGTH,
        description="Search event title, description, or campaign code (max 100 characters).",
    )
    page: int = Field(default=1, ge=1, description="Page number (1-based).")
    limit: int = Field(default=20, ge=1, le=100, description="Page size (max 100).")
    sort: Literal["start_date", "title", "created_at", "end_date"] = Field(
        default="start_date",
        description="Allow-listed sort field.",
    )

    @property
    def offset(self) -> int:
        """SQL offset for the current page."""
        return (self.page - 1) * self.limit

    @model_validator(mode="after")
    def validate_range(self) -> Self:
        """Ensure filter bounds are valid and ordered when both provided."""
        if self.start_date:
            try:
                parse_start_bound(self.start_date)
            except ValueError as exc:
                raise ValueError("start_date must be a valid ISO 8601 date or datetime.") from exc
        if self.end_date:
            try:
                parse_end_bound(self.end_date)
            except ValueError as exc:
                raise ValueError("end_date must be a valid ISO 8601 date or datetime.") from exc
        validate_bounds_order(self.parsed_bounds())
        return self

    def parsed_bounds(self) -> DateTimeBounds:
        """Datetime filter bounds; a date-only end_date becomes an exclusive next-day bound."""
        return parse_datetime_bounds(self.start_date, self.end_date)


class EventData(BaseModel):
    """Single calendar event for API responses."""

    id: str = Field(..., description="Event UUID.")
    title: str = Field(..., description="Event title.")
    subtitle: str | None = Field(
        default=None,
        description="Optional subtitle for week calendar UI.",
    )
    start_date: str = Field(..., description="Start datetime in ISO 8601 UTC.")
    end_date: str = Field(..., description="End datetime in ISO 8601 UTC.")
    description: str | None = Field(default=None, description="Optional description.")
    campaign_code: str | None = Field(
        default=None,
        description="Marketing campaign code when set.",
        examples=["C3-M9-Y26"],
    )
    cost: float | None = Field(
        default=None,
        description="Optional event cost.",
        examples=[1250.5],
    )
    link: str | None = Field(default=None, description="Optional deep link for the event.")
    profile: str | None = Field(default=None, description="Optional profile label for UI.")

    @classmethod
    def from_event(cls, event: CalendarEvent) -> Self:
        """Map ORM entity to response DTO."""
        cost_value: float | None = None
        if event.cost is not None:
            cost_value = float(event.cost)
        return cls(
            id=str(event.id),
            title=event.title,
            subtitle=None,
            start_date=format_iso_datetime(event.start_date),
            end_date=format_iso_datetime(event.end_date),
            description=event.description,
            campaign_code=event.campaign_code,
            cost=cost_value,
            link=None,
            profile=None,
        )


class EventListData(BaseModel):
    """Paginated calendar events list."""

    events: list[EventData] = Field(..., description="Events for the current page.")
    items: list[EventData] = Field(
        ...,
        description="Alias of events for standard pagination clients.",
    )
    total_count: int = Field(..., description="Total events matching the query.")
    page: int
    limit: int
    total: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def from_page(
        cls,
        events: list[CalendarEvent],
        *,
        total: int,
        page: int,
        limit: int,
    ) -> Self:
        """Build list response with pagination metadata."""
        mapped = [EventData.from_event(item) for item in events]
        meta = PageMeta.from_total(total=total, page=page, limit=limit)
        return cls(
            events=mapped,
            items=mapped,
            total_count=total,
            page=meta.page,
            limit=meta.limit,
            total=meta.total,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_previous=meta.has_previous,
        )


class EventCreateSuccessResponse(ApiSuccessResponse[EventData]):
    """201 response for event creation."""


class EventUpdateSuccessResponse(ApiSuccessResponse[EventData]):
    """200 response for event update."""


class EventDetailSuccessResponse(ApiSuccessResponse[EventData]):
    """200 response for a single event."""


class EventListSuccessResponse(ApiSuccessResponse[EventListData]):
    """200 response for event list."""