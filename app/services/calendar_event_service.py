"""Week calendar event business logic."""

import uuid
from datetime import datetime

from app.exceptions.domain import BadRequestError, ConflictError, NotFoundError
from app.models.calendar_event import CalendarEvent
from app.repositories.calendar_event_repository import CalendarEventRepository
from app.schemas.calendar_event import EventCreateRequest, EventListQuery, EventUpdateRequest
from app.utils.datetime_parse import format_iso_datetime, parse_iso_datetime


class CalendarEventService:
    """Use cases for marketing week calendar events."""

    def __init__(self, event_repository: CalendarEventRepository) -> None:
        self._events = event_repository

    def _parse_event_window(
        self,
        *,
        start_raw: str,
        end_raw: str,
    ) -> tuple[datetime, datetime]:
        """Parse and validate start/end datetimes."""
        try:
            start = parse_iso_datetime(start_raw)
            end = parse_iso_datetime(end_raw)
        except ValueError as exc:
            raise BadRequestError(
                "Invalid datetime format. Use ISO 8601 (e.g. 2023-09-01T00:00:00Z).",
                code="INVALID_DATETIME",
                fields={"start_date": "Invalid datetime.", "end_date": "Invalid datetime."},
            ) from exc
        if end < start:
            raise BadRequestError(
                "End date must be on or after start date.",
                code="INVALID_DATETIME_RANGE",
                fields={"end_date": "End date must be on or after start date."},
            )
        return start, end

    def create_event(
        self,
        payload: EventCreateRequest,
        *,
        created_by_id: uuid.UUID | None,
    ) -> CalendarEvent:
        """Create a calendar event after validation."""
        start, end = self._parse_event_window(
            start_raw=payload.start_date,
            end_raw=payload.end_date,
        )
        if self._events.get_by_title(payload.title):
            raise ConflictError(
                "An event with this title already exists.",
                code="EVENT_TITLE_EXISTS",
            )

        event = CalendarEvent(
            title=payload.title,
            start_date=start,
            end_date=end,
            description=payload.description,
            created_by_id=created_by_id,
            is_active=True,
        )
        return self._events.create(event)

    def list_events(self, query: EventListQuery) -> tuple[list[CalendarEvent], int]:
        """List events with optional overlap filters and pagination."""
        range_start, range_end = query.parsed_range()
        return self._events.list_active(
            range_start=range_start,
            range_end=range_end,
            offset=query.offset,
            limit=query.limit,
        )

    def update_event(self, event_id: uuid.UUID, payload: EventUpdateRequest) -> CalendarEvent:
        """Update an event or raise not found."""
        event = self._events.get_by_id(event_id)
        if event is None:
            raise NotFoundError("Event not found.", code="EVENT_NOT_FOUND")

        if payload.title is not None and payload.title != event.title:
            if self._events.get_by_title(payload.title, exclude_id=event_id):
                raise ConflictError(
                    "An event with this title already exists.",
                    code="EVENT_TITLE_EXISTS",
                )
            event.title = payload.title

        if payload.start_date is not None or payload.end_date is not None:
            start_raw = (
                payload.start_date
                if payload.start_date is not None
                else format_iso_datetime(event.start_date)
            )
            end_raw = (
                payload.end_date
                if payload.end_date is not None
                else format_iso_datetime(event.end_date)
            )
            new_start, new_end = self._parse_event_window(start_raw=start_raw, end_raw=end_raw)
            event.start_date = new_start
            event.end_date = new_end

        if payload.description is not None:
            event.description = payload.description

        return self._events.save(event)

    def delete_event(self, event_id: uuid.UUID) -> None:
        """Soft-delete an event."""
        event = self._events.get_by_id(event_id)
        if event is None:
            raise NotFoundError("Event not found.", code="EVENT_NOT_FOUND")
        self._events.soft_delete(event)