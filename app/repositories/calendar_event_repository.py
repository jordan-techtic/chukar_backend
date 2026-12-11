"""Calendar event persistence queries."""

import uuid
from datetime import datetime, time, timedelta

from sqlalchemy import func, or_, select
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

    def get_by_title_on_start_date(
        self,
        title: str,
        start_date: datetime,
        *,
        exclude_id: uuid.UUID | None = None,
    ) -> CalendarEvent | None:
        """Return an active event with the same title on the same calendar start day."""
        tzinfo = start_date.tzinfo
        day_start = datetime.combine(start_date.date(), time.min, tzinfo=tzinfo)
        day_end = day_start + timedelta(days=1)
        stmt = select(CalendarEvent).where(
            CalendarEvent.title == title,
            CalendarEvent.is_active.is_(True),
            CalendarEvent.start_date >= day_start,
            CalendarEvent.start_date < day_end,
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
        search: str | None,
        offset: int,
        limit: int,
        sort_field: str,
        sort_desc: bool,
    ) -> tuple[list[CalendarEvent], int]:
        """Return paginated active events overlapping an optional datetime range."""
        filters = [CalendarEvent.is_active.is_(True)]
        if range_start is not None:
            filters.append(CalendarEvent.end_date >= range_start)
        if range_end is not None:
            filters.append(CalendarEvent.start_date <= range_end)
        if search:
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    CalendarEvent.title.ilike(term),
                    CalendarEvent.description.ilike(term),
                    CalendarEvent.campaign_code.ilike(term),
                )
            )

        count_stmt = select(func.count()).select_from(CalendarEvent).where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        order_column = self._sort_column(sort_field)
        ordering = order_column.desc() if sort_desc else order_column.asc()
        tie_breaker = CalendarEvent.id.asc()

        stmt = (
            select(CalendarEvent)
            .where(*filters)
            .order_by(ordering, tie_breaker)
            .offset(offset)
            .limit(limit)
        )
        rows = list(self._db.scalars(stmt).all())
        return rows, total

    @staticmethod
    def _sort_column(sort_field: str):
        """Map allow-listed sort keys to ORM columns."""
        mapping = {
            "start_date": CalendarEvent.start_date,
            "end_date": CalendarEvent.end_date,
            "title": CalendarEvent.title,
            "created_at": CalendarEvent.created_at,
        }
        return mapping[sort_field]