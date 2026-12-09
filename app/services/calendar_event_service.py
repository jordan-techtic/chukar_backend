"""Calendar event business logic."""

import uuid
from datetime import datetime

from app.exceptions.domain import BadRequestError, ConflictError, NotFoundError
from app.models.calendar_event import CalendarEvent
from app.repositories.calendar_event_repository import CalendarEventRepository
from app.schemas.calendar_event import (
    EventCreateRequest,
    EventListData,
    EventResponse,
    EventUpdateRequest,
)
from app.schemas.pagination import PaginationParams, build_pagination_meta
from app.utils.datetime_parse import format_iso_datetime, parse_iso_datetime


class CalendarEventService:
    """CRUD operations for week-calendar events."""

    def __init__(self, repository: CalendarEventRepository) -> None:
        self._repository = repository

    @staticmethod
    def _serialize(event: CalendarEvent) -> EventResponse:
        """Map ORM event to API response."""
        return EventResponse(
            id=str(event.id),
            title=event.title,
            start_date=format_iso_datetime(event.start_date),
            end_date=format_iso_datetime(event.end_date),
            description=event.description,
        )

    @staticmethod
    def _validate_range(start: datetime, end: datetime) -> None:
        """Ensure end is not before start."""
        if end < start:
            raise BadRequestError(
                message="end_date must be on or after start_date.",
                code="INVALID_DATE_RANGE",
            )

    def list_events(
        self,
        *,
        search: str | None,
        start_date: str | None,
        end_date: str | None,
        pagination: PaginationParams,
    ) -> EventListData:
        """Return paginated active events."""
        range_start = (
            parse_iso_datetime(start_date, field_name="start_date") if start_date else None
        )
        range_end = parse_iso_datetime(end_date, field_name="end_date") if end_date else None
        if range_start and range_end and range_end < range_start:
            raise BadRequestError(
                message="end_date must be on or after start_date for the query range.",
                code="INVALID_DATE_RANGE",
            )

        items, total = self._repository.list_events(
            search=search,
            range_start=range_start,
            range_end=range_end,
            offset=pagination.offset,
            limit=pagination.limit,
        )
        serialized = [self._serialize(item) for item in items]
        meta = build_pagination_meta(total=total, page=pagination.page, limit=pagination.limit)
        return EventListData.from_page(serialized, meta)

    def create_event(self, payload: EventCreateRequest) -> EventResponse:
        """
        Create a calendar event.

        Raises:
            ConflictError: Duplicate title at the same start time.
        """
        start = parse_iso_datetime(payload.start_date, field_name="start_date")
        end = parse_iso_datetime(payload.end_date, field_name="end_date")
        self._validate_range(start, end)
        if self._repository.exists_title_start(payload.title, start, exclude_id=None):
            raise ConflictError(
                message="An event with this title and start date already exists.",
                code="EVENT_ALREADY_EXISTS",
            )
        event = CalendarEvent(
            title=payload.title,
            description=payload.description,
            start_date=start,
            end_date=end,
            is_active=True,
        )
        created = self._repository.create(event)
        return self._serialize(created)

    def update_event(self, event_id: uuid.UUID, payload: EventUpdateRequest) -> EventResponse:
        """
        Update an existing event.

        Raises:
            NotFoundError: Event not found.
            ConflictError: Duplicate title/start combination.
        """
        event = self._repository.get_active_by_id(event_id)
        if event is None:
            raise NotFoundError("Event not found.")

        new_title = payload.title if payload.title is not None else event.title
        new_start = (
            parse_iso_datetime(payload.start_date, field_name="start_date")
            if payload.start_date is not None
            else event.start_date
        )
        new_end = (
            parse_iso_datetime(payload.end_date, field_name="end_date")
            if payload.end_date is not None
            else event.end_date
        )
        self._validate_range(new_start, new_end)
        if self._repository.exists_title_start(new_title, new_start, exclude_id=event.id):
            raise ConflictError(
                message="An event with this title and start date already exists.",
                code="EVENT_ALREADY_EXISTS",
            )

        event.title = new_title
        event.start_date = new_start
        event.end_date = new_end
        if payload.description is not None:
            event.description = payload.description

        updated = self._repository.save(event)
        return self._serialize(updated)

    def delete_event(self, event_id: uuid.UUID) -> None:
        """
        Soft-delete an event.

        Raises:
            NotFoundError: Event not found.
        """
        event = self._repository.get_active_by_id(event_id)
        if event is None:
            raise NotFoundError("Event not found.")
        self._repository.soft_delete(event)