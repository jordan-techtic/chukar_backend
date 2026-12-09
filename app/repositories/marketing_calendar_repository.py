"""Unified marketing calendar feed queries."""

from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.calendar_event import CalendarEvent
from app.models.calendar_note import CalendarNote


class MarketingCalendarRepository:
    """Reads calendar events and notes for a merged feed."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def count_feed(
        self,
        *,
        search: str | None,
        range_start: datetime | None,
        range_end: datetime | None,
    ) -> int:
        """Count active feed rows matching filters."""
        return self._count_events(search, range_start, range_end) + self._count_notes(
            search, range_start, range_end
        )

    def list_feed_page(
        self,
        *,
        search: str | None,
        range_start: datetime | None,
        range_end: datetime | None,
        offset: int,
        limit: int,
    ) -> list[tuple[str, CalendarEvent | CalendarNote]]:
        """Return one page of merged feed items ordered by sort time descending."""
        events = self._fetch_events(search, range_start, range_end)
        notes = self._fetch_notes(search, range_start, range_end)
        merged: list[tuple[str, CalendarEvent | CalendarNote, datetime]] = []
        for event in events:
            merged.append(("event", event, event.start_date))
        for note in notes:
            merged.append(("note", note, note.created_at))
        merged.sort(key=lambda row: (row[2], str(row[1].id)), reverse=True)
        sliced = merged[offset : offset + limit]
        return [(kind, obj) for kind, obj, _ in sliced]

    def _event_filters(
        self,
        search: str | None,
        range_start: datetime | None,
        range_end: datetime | None,
    ) -> list:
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
                )
            )
        return filters

    def _note_filters(
        self,
        search: str | None,
        range_start: datetime | None,
        range_end: datetime | None,
    ) -> list:
        filters = [CalendarNote.is_active.is_(True)]
        if range_start is not None:
            filters.append(CalendarNote.created_at >= range_start)
        if range_end is not None:
            filters.append(CalendarNote.created_at <= range_end)
        if search:
            term = f"%{search.strip()}%"
            filters.append(
                or_(CalendarNote.title.ilike(term), CalendarNote.content.ilike(term))
            )
        return filters

    def _count_events(
        self,
        search: str | None,
        range_start: datetime | None,
        range_end: datetime | None,
    ) -> int:
        filters = self._event_filters(search, range_start, range_end)
        stmt = select(func.count()).select_from(CalendarEvent).where(*filters)
        return int(self._db.scalar(stmt) or 0)

    def _count_notes(
        self,
        search: str | None,
        range_start: datetime | None,
        range_end: datetime | None,
    ) -> int:
        filters = self._note_filters(search, range_start, range_end)
        stmt = select(func.count()).select_from(CalendarNote).where(*filters)
        return int(self._db.scalar(stmt) or 0)

    def _fetch_events(
        self,
        search: str | None,
        range_start: datetime | None,
        range_end: datetime | None,
    ) -> list[CalendarEvent]:
        filters = self._event_filters(search, range_start, range_end)
        stmt = (
            select(CalendarEvent)
            .where(*filters)
            .order_by(CalendarEvent.start_date.desc(), CalendarEvent.id.asc())
        )
        return list(self._db.scalars(stmt).all())

    def _fetch_notes(
        self,
        search: str | None,
        range_start: datetime | None,
        range_end: datetime | None,
    ) -> list[CalendarNote]:
        filters = self._note_filters(search, range_start, range_end)
        stmt = (
            select(CalendarNote)
            .where(*filters)
            .order_by(CalendarNote.created_at.desc(), CalendarNote.id.asc())
        )
        return list(self._db.scalars(stmt).all())