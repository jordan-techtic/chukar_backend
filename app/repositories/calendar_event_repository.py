"""Calendar event persistence."""

import uuid
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.calendar_event import CalendarEvent


class CalendarEventRepository:
    """Database access for week-calendar events."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, event: CalendarEvent) -> CalendarEvent:
        """Persist a new event."""
        self._db.add(event)
        self._db.commit()
        self._db.refresh(event)
        return event

    def get_active_by_id(self, event_id: uuid.UUID) -> CalendarEvent | None:
        """Return an active event by id."""
        event = self._db.get(CalendarEvent, event_id)
        if event is None or not event.is_active:
            return None
        return event

    def exists_title_start(self, title: str, start_date: datetime, *, exclude_id: uuid.UUID | None) -> bool:
        """Return True if another active event shares title and start."""
        statement = select(CalendarEvent.id).where(
            CalendarEvent.title == title,
            CalendarEvent.start_date == start_date,
            CalendarEvent.is_active.is_(True),
        )
        if exclude_id is not None:
            statement = statement.where(CalendarEvent.id != exclude_id)
        return self._db.scalar(statement) is not None

    def soft_delete(self, event: CalendarEvent) -> None:
        """Mark an event inactive."""
        event.is_active = False
        self._db.commit()

    def list_events(
        self,
        *,
        search: str | None,
        range_start: datetime | None,
        range_end: datetime | None,
        offset: int,
        limit: int,
    ) -> tuple[list[CalendarEvent], int]:
        """List active events with optional search and overlap filters."""
        filters = [CalendarEvent.is_active.is_(True)]
        if search:
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    CalendarEvent.title.ilike(term),
                    CalendarEvent.description.ilike(term),
                )
            )
        if range_start is not None and range_end is not None:
            filters.append(CalendarEvent.start_date <= range_end)
            filters.append(CalendarEvent.end_date >= range_start)

        count_stmt = select(func.count()).select_from(CalendarEvent).where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        statement = (
            select(CalendarEvent)
            .where(*filters)
            .order_by(CalendarEvent.start_date.asc(), CalendarEvent.title.asc(), CalendarEvent.id.asc())
            .offset(offset)
            .limit(limit)
        )
        return list(self._db.scalars(statement).all()), total

    def save(self, event: CalendarEvent) -> CalendarEvent:
        """Flush updates to an existing event."""
        self._db.commit()
        self._db.refresh(event)
        return event