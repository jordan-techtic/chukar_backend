"""Unified marketing calendar feed schemas."""

from datetime import date
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, model_validator

from app.models.activity import Activity
from app.models.calendar_event import CalendarEvent
from app.models.calendar_note import CalendarNote
from app.schemas.common import ApiSuccessResponse
from app.schemas.frontend_compat import FrontendUiFields
from app.schemas.pagination import PageMeta
from app.utils.date_bounds import (
    DateTimeBounds,
    bound_to_date,
    parse_datetime_bounds,
    parse_end_bound,
    parse_start_bound,
    validate_bounds_order,
)
from app.utils.datetime_parse import format_iso_datetime
from app.utils.like import MAX_SEARCH_LENGTH


class CalendarListQuery(BaseModel):
    """Query parameters for GET /marketing-team-member/calendar."""

    view: Literal["feed", "historical"] = Field(
        default="feed",
        description=(
            "`feed` returns events and notes; `historical` returns activities with metrics."
        ),
        examples=["feed"],
    )
    search: str | None = Field(
        default=None,
        max_length=MAX_SEARCH_LENGTH,
        description="Search titles and descriptions (max 100 characters).",
    )
    start_date: str | None = Field(
        default=None,
        description="Filter range start (YYYY-MM-DD or ISO 8601 datetime).",
        examples=["2023-09-01T00:00:00Z"],
    )
    end_date: str | None = Field(
        default=None,
        description=(
            "Filter range end (YYYY-MM-DD or ISO 8601 datetime). A date-only value "
            "includes the whole day."
        ),
        examples=["2023-09-30T23:59:59Z"],
    )
    page: int = Field(default=1, ge=1, description="Page number (1-based).")
    limit: int = Field(default=20, ge=1, le=100, description="Page size (max 100).")

    @property
    def offset(self) -> int:
        """SQL offset for the current page."""
        return (self.page - 1) * self.limit

    @model_validator(mode="after")
    def validate_range(self) -> Self:
        """Validate optional ISO date or datetime bounds."""
        if self.start_date:
            try:
                parse_start_bound(self.start_date)
            except ValueError as exc:
                raise ValueError(
                    "start_date must be a valid ISO 8601 date or datetime.",
                ) from exc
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

    def parsed_activity_date_range(self) -> tuple[date | None, date | None]:
        """Inclusive calendar-date bounds for DATE columns (historical activities)."""
        start = bound_to_date(self.start_date) if self.start_date else None
        end = bound_to_date(self.end_date) if self.end_date else None
        return start, end


class HistoricalActivityData(FrontendUiFields):
    """Historical week-calendar activity row with performance metric."""

    id: str = Field(..., description="Activity UUID.")
    name: str = Field(..., description="Activity display name.", examples=["Activity 1"])
    date: str = Field(..., description="Activity date (YYYY-MM-DD).", examples=["2023-09-01"])
    financial_metric: str | None = Field(
        default=None,
        description=(
            "Formatted Klaviyo revenue for the activity's campaign_code (e.g. `$2,882.97`). "
            "Null when there is no campaign_code, Klaviyo is not configured or failed, or "
            "the code matches no Klaviyo campaign; see `data_source_status`."
        ),
        examples=["$2,882.97"],
    )
    data_source_status: str = Field(
        default="ok",
        description=(
            "Revenue lookup outcome: ok, not_configured, error, not_found, no_campaign_code."
        ),
        examples=["ok"],
    )
    description: str | None = Field(default=None, description="Activity notes/description.")
    event_subtitle: str | None = Field(
        default=None,
        description="Event subtitle for week calendar historical UI.",
    )

    @classmethod
    def from_activity(
        cls,
        activity: Activity,
        *,
        financial_metric: str | None,
        data_source_status: str = "ok",
    ) -> Self:
        """Map ORM activity to historical calendar DTO.

        ``date`` is ``scheduled_date`` falling back to ``end_date`` -- the same expression
        the repository filters and sorts on.
        """
        activity_date = activity.scheduled_date or activity.end_date
        return cls(
            id=str(activity.id),
            name=activity.activity_name,
            date=activity_date.isoformat(),
            financial_metric=financial_metric,
            data_source_status=data_source_status,
            description=activity.description,
            event_subtitle=activity.event_subtitle,
        )


class HistoricalCalendarListData(BaseModel):
    """Paginated historical activities for week-calendar view."""

    view: Literal["historical"] = "historical"
    data_source_status: str = Field(
        default="ok",
        description=(
            "Klaviyo revenue lookup outcome for this page: ok, not_configured or error."
        ),
    )
    activities: list[HistoricalActivityData] = Field(
        ...,
        description="Historical activities for the current page.",
    )
    items: list[HistoricalActivityData] = Field(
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
        rows: list[HistoricalActivityData],
        *,
        total: int,
        page: int,
        limit: int,
        data_source_status: str = "ok",
    ) -> Self:
        """Build historical list response with pagination metadata."""
        meta = PageMeta.from_total(total=total, page=page, limit=limit)
        return cls(
            data_source_status=data_source_status,
            activities=rows,
            items=rows,
            total_count=total,
            page=meta.page,
            limit=meta.limit,
            total=meta.total,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_previous=meta.has_previous,
        )


class CalendarFeedEventData(FrontendUiFields):
    """Single row in the unified calendar feed."""

    id: str = Field(..., description="Item UUID.")
    item_type: str = Field(..., description="Either event or note.")
    title: str = Field(..., description="Display title.")
    name: str = Field(..., description="Alias of title for UI bindings.")
    start_date: str = Field(..., description="Start datetime ISO 8601 UTC.")
    end_date: str = Field(..., description="End datetime ISO 8601 UTC.")
    description: str | None = Field(
        default=None,
        description="Optional description or note body.",
    )

    @classmethod
    def from_event(cls, event: CalendarEvent) -> Self:
        """Map a calendar event."""
        return cls(
            id=str(event.id),
            item_type="event",
            title=event.title,
            name=event.title,
            start_date=format_iso_datetime(event.start_date),
            end_date=format_iso_datetime(event.end_date),
            description=event.description,
        )

    @classmethod
    def from_note(cls, note: CalendarNote) -> Self:
        """Map a calendar note."""
        stamp = format_iso_datetime(note.created_at)
        return cls(
            id=str(note.id),
            item_type="note",
            title=note.title,
            name=note.title,
            start_date=stamp,
            end_date=stamp,
            description=note.content,
        )


class CalendarListData(BaseModel):
    """Paginated unified calendar feed."""

    view: Literal["feed"] = "feed"
    events: list[CalendarFeedEventData] = Field(
        ...,
        description="Calendar feed items for the current page.",
    )
    items: list[CalendarFeedEventData] = Field(
        ...,
        description="Alias of events for pagination clients.",
    )
    total_count: int = Field(..., description="Total items matching the query.")
    page: int
    limit: int
    total: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def from_page(
        cls,
        rows: list[CalendarFeedEventData],
        *,
        total: int,
        page: int,
        limit: int,
    ) -> Self:
        """Build list response with pagination metadata."""
        meta = PageMeta.from_total(total=total, page=page, limit=limit)
        return cls(
            events=rows,
            items=rows,
            total_count=total,
            page=meta.page,
            limit=meta.limit,
            total=meta.total,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_previous=meta.has_previous,
        )


CalendarResponseData = Annotated[
    CalendarListData | HistoricalCalendarListData,
    Field(discriminator="view"),
]


class CalendarListSuccessResponse(ApiSuccessResponse[CalendarListData]):
    """200 response for unified calendar feed list."""


class HistoricalCalendarListSuccessResponse(ApiSuccessResponse[HistoricalCalendarListData]):
    """200 response for historical week-calendar activities."""


class CalendarCombinedSuccessResponse(ApiSuccessResponse[CalendarResponseData]):
    """200 response for GET /calendar (feed or historical via `view` query)."""