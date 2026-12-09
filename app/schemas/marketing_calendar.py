"""Unified marketing calendar feed schemas."""

from datetime import datetime
from typing import Self

from pydantic import BaseModel, Field, model_validator

from app.models.calendar_event import CalendarEvent
from app.models.calendar_note import CalendarNote
from app.schemas.common import ApiSuccessResponse
from app.schemas.pagination import PageMeta
from app.utils.datetime_parse import format_iso_datetime, parse_iso_datetime


class CalendarListQuery(BaseModel):
    """Query parameters for GET /marketing-team-member/calendar."""

    search: str | None = Field(default=None, description="Search titles and descriptions.")
    start_date: str | None = Field(
        default=None,
        description="Filter range start (ISO 8601 datetime).",
        examples=["2023-09-01T00:00:00Z"],
    )
    end_date: str | None = Field(
        default=None,
        description="Filter range end (ISO 8601 datetime).",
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
        """Validate optional ISO datetimes."""
        start: datetime | None = None
        end: datetime | None = None
        if self.start_date:
            try:
                start = parse_iso_datetime(self.start_date)
            except ValueError as exc:
                raise ValueError("start_date must be a valid ISO 8601 datetime.") from exc
        if self.end_date:
            try:
                end = parse_iso_datetime(self.end_date)
            except ValueError as exc:
                raise ValueError("end_date must be a valid ISO 8601 datetime.") from exc
        if start and end and end < start:
            raise ValueError("end_date must be on or after start_date.")
        return self

    def parsed_range(self) -> tuple[datetime | None, datetime | None]:
        """Return parsed filter datetimes."""
        start = parse_iso_datetime(self.start_date) if self.start_date else None
        end = parse_iso_datetime(self.end_date) if self.end_date else None
        return start, end


class CalendarFeedEventData(BaseModel):
    """Single row in the unified calendar feed."""

    id: str = Field(..., description="Item UUID.")
    item_type: str = Field(..., description="Either event or note.")
    title: str = Field(..., description="Display title.")
    start_date: str = Field(..., description="Start datetime ISO 8601 UTC.")
    end_date: str = Field(..., description="End datetime ISO 8601 UTC.")
    description: str | None = Field(
        default=None,
        description="Optional description or note body.",
    )
    link: str | None = Field(default=None, description="Optional deep link.")
    profile: str | None = Field(default=None, description="Optional profile label.")

    @classmethod
    def from_event(cls, event: CalendarEvent) -> Self:
        """Map a calendar event."""
        return cls(
            id=str(event.id),
            item_type="event",
            title=event.title,
            start_date=format_iso_datetime(event.start_date),
            end_date=format_iso_datetime(event.end_date),
            description=event.description,
            link=None,
            profile=None,
        )

    @classmethod
    def from_note(cls, note: CalendarNote) -> Self:
        """Map a calendar note."""
        stamp = format_iso_datetime(note.created_at)
        return cls(
            id=str(note.id),
            item_type="note",
            title=note.title,
            start_date=stamp,
            end_date=stamp,
            description=note.content,
            link=None,
            profile=None,
        )


class CalendarListData(BaseModel):
    """Paginated unified calendar feed."""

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


class CalendarListSuccessResponse(ApiSuccessResponse[CalendarListData]):
    """200 response for unified calendar list."""