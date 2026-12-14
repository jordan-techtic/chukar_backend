"""Week calendar event business logic."""

import uuid
from datetime import datetime

from app.exceptions.domain import BadRequestError, ConflictError, NotFoundError
from app.models.calendar_event import CalendarEvent
from app.repositories.calendar_event_repository import CalendarEventRepository
from app.schemas.calendar_event import EventCreateRequest, EventListQuery, EventUpdateRequest
from app.services.audit_log_service import AuditLogService, audit_scope
from app.utils.datetime_parse import format_iso_datetime, parse_iso_datetime


class CalendarEventService:
    """Use cases for marketing week calendar events."""

    def __init__(
        self,
        event_repository: CalendarEventRepository,
        audit_log_service: AuditLogService | None = None,
    ) -> None:
        self._events = event_repository
        self._audit = audit_log_service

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
        """Create a calendar event after validation (audited; actor = created_by_id)."""
        with audit_scope(
            self._audit,
            user_id=created_by_id,
            action=f"Created event {payload.title}",
            action_type="Create",
        ) as audit:
            start, end = self._parse_event_window(
                start_raw=payload.start_date,
                end_raw=payload.end_date,
            )
            if self._events.get_by_title_on_start_date(payload.title, start):
                raise ConflictError(
                    "An event with this title already exists on the same start date.",
                    code="EVENT_TITLE_EXISTS",
                )

            event = CalendarEvent(
                title=payload.title,
                start_date=start,
                end_date=end,
                description=payload.description,
                campaign_code=payload.campaign_code,
                cost=payload.cost,
                created_by_id=created_by_id,
                is_active=True,
            )
            audit.stage()
            return self._events.create(event)

    def get_event(self, event_id: uuid.UUID) -> CalendarEvent:
        """Return one active event or raise not found."""
        event = self._events.get_by_id(event_id)
        if event is None:
            raise NotFoundError("Event not found.", code="EVENT_NOT_FOUND")
        return event

    def list_events(self, query: EventListQuery) -> tuple[list[CalendarEvent], int]:
        """List events with optional overlap filters and pagination."""
        sort_desc = query.sort in {"start_date", "end_date", "created_at"}
        return self._events.list_active(
            bounds=query.parsed_bounds(),
            search=query.search,
            offset=query.offset,
            limit=query.limit,
            sort_field=query.sort,
            sort_desc=sort_desc,
        )

    def update_event(
        self,
        event_id: uuid.UUID,
        payload: EventUpdateRequest,
        *,
        actor_user_id: uuid.UUID | None = None,
    ) -> CalendarEvent:
        """Update an event or raise not found (audited)."""
        with audit_scope(
            self._audit,
            user_id=actor_user_id,
            action=f"Updated event {payload.title or event_id}",
            action_type="Update",
        ) as audit:
            event = self._update_event(event_id, payload)
            audit.stage(f"Updated event {event.title}")
            return self._events.save(event)

    def _update_event(self, event_id: uuid.UUID, payload: EventUpdateRequest) -> CalendarEvent:
        """Apply validated changes to the event (not yet committed)."""
        event = self._events.get_by_id(event_id)
        if event is None:
            raise NotFoundError("Event not found.", code="EVENT_NOT_FOUND")

        new_start = event.start_date
        new_end = event.end_date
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

        effective_title = payload.title if payload.title is not None else event.title
        if payload.title is not None and effective_title != event.title:
            event.title = payload.title
        if self._events.get_by_title_on_start_date(
            effective_title,
            new_start,
            exclude_id=event_id,
        ):
            raise ConflictError(
                "An event with this title already exists on the same start date.",
                code="EVENT_TITLE_EXISTS",
            )

        if payload.description is not None:
            event.description = payload.description
        if payload.campaign_code is not None:
            event.campaign_code = payload.campaign_code
        if payload.cost is not None:
            event.cost = payload.cost
        return event

    def delete_event(
        self,
        event_id: uuid.UUID,
        *,
        actor_user_id: uuid.UUID | None = None,
    ) -> None:
        """Soft-delete an event (audited)."""
        with audit_scope(
            self._audit,
            user_id=actor_user_id,
            action=f"Deleted event {event_id}",
            action_type="Delete",
        ) as audit:
            event = self._events.get_by_id(event_id)
            if event is None:
                raise NotFoundError("Event not found.", code="EVENT_NOT_FOUND")
            audit.stage(f"Deleted event {event.title}")
            self._events.soft_delete(event)