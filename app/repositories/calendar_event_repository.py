"""Calendar event persistence queries."""

import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.calendar_event import CalendarEvent


class CalendarEventRepository:
    """Data access for week calendar events."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, event_id: uuid.UUID) -> CalendarEvent | None:
        """Load an active event by id."""
        event = self._db.get(CalendarEvent, event_id)
        if event is None or not event.is_active:
            return None
        return event

    def get_by_title(
        self,
        title: str,
        *,
        exclude_id: uuid.UUID | None = None,
    ) -> CalendarEvent | None:
        """Load an active event with the same title."""
        stmt = select(CalendarEvent).where(
            CalendarEvent.title == title,
            CalendarEvent.is_active.is_(True),
        )
        if exclude_id is not None:
            stmt = stmt.where(CalendarEvent.id != exclude_id)
        return self._db.scalars(stmt).first()

    def create(self, event: CalendarEvent) -> CalendarEvent:
        """Persist a new event."""
        self._db.add(event)
        self._db.commit()
        self._db.refresh(event)
        return event

    def save(self, event: CalendarEvent) -> CalendarEvent:
        """Commit changes to an existing event."""
        self._db.add(event)
        self._db.commit()
        self._db.refresh(event)
        return event

    def soft_delete(self, event: CalendarEvent) -> None:
        """Mark an event inactive."""
        event.is_active = False
        self._db.add(event)
        self._db.commit()

    def list_active(
        self,
        *,
        range_start: datetime | None,
        range_end: datetime | None,
        offset: int,
        limit: int,
    ) -> tuple[list[CalendarEvent], int]:
        """Return paginated active events overlapping an optional datetime range."""
        filters = [CalendarEvent.is_active.is_(True)]
        if range_start is not None:
            filters.append(CalendarEvent.end_date >= range_start)
        if range_end is not None:
            filters.append(CalendarEvent.start_date <= range_end)

        count_stmt = select(func.count()).select_from(CalendarEvent).where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        stmt = (
            select(CalendarEvent)
            .where(*filters)
            .order_by(CalendarEvent.start_date.asc(), CalendarEvent.id.asc())
            .offset(offset)
            .limit(limit)
        )
        rows = list(self._db.scalars(stmt).all())
        return rows, total