"""Unified marketing calendar feed and historical activity queries."""

import uuid
from datetime import date

from sqlalchemy import func, literal, or_, select, union_all
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.calendar_event import CalendarEvent
from app.models.calendar_note import CalendarNote
from app.utils.date_bounds import DateTimeBounds
from app.utils.like import LIKE_ESCAPE_CHAR, like_contains_pattern

FeedRow = tuple[str, CalendarEvent | CalendarNote]


def historical_activity_date():  # type: ignore[no-untyped-def]
    """The single date expression used to filter, sort, and display historical activities."""
    return func.coalesce(Activity.scheduled_date, Activity.end_date)


class MarketingCalendarRepository:
    """Reads calendar events and notes for a merged feed, and historical activities."""

    def __init__(self, db: Session) -> None:
        self._db = db

    # ------------------------------------------------------------------ feed

    def _event_filters(self, search: str | None, bounds: DateTimeBounds) -> list:
        filters = [CalendarEvent.is_active.is_(True)]
        if bounds.start is not None:
            filters.append(CalendarEvent.end_date >= bounds.start)
        if bounds.end is not None:
            # Overlap: event starts before the range end.
            filters.append(bounds.end_condition(CalendarEvent.start_date))
        if search and search.strip():
            pattern = like_contains_pattern(search)
            filters.append(
                or_(
                    CalendarEvent.title.ilike(pattern, escape=LIKE_ESCAPE_CHAR),
                    CalendarEvent.description.ilike(pattern, escape=LIKE_ESCAPE_CHAR),
                )
            )
        return filters

    def _note_filters(self, search: str | None, bounds: DateTimeBounds) -> list:
        filters = [CalendarNote.is_active.is_(True)]
        if bounds.start is not None:
            filters.append(CalendarNote.created_at >= bounds.start)
        if bounds.end is not None:
            filters.append(bounds.end_condition(CalendarNote.created_at))
        if search and search.strip():
            pattern = like_contains_pattern(search)
            filters.append(
                or_(
                    CalendarNote.title.ilike(pattern, escape=LIKE_ESCAPE_CHAR),
                    CalendarNote.content.ilike(pattern, escape=LIKE_ESCAPE_CHAR),
                )
            )
        return filters

    def _feed_union(self, search: str | None, bounds: DateTimeBounds):  # type: ignore[no-untyped-def]
        events = select(
            CalendarEvent.id.label("id"),
            literal("event").label("kind"),
            CalendarEvent.start_date.label("sort_ts"),
        ).where(*self._event_filters(search, bounds))
        notes = select(
            CalendarNote.id.label("id"),
            literal("note").label("kind"),
            CalendarNote.created_at.label("sort_ts"),
        ).where(*self._note_filters(search, bounds))
        return union_all(events, notes).subquery("feed")

    def count_feed(self, *, search: str | None, bounds: DateTimeBounds) -> int:
        """Count active feed rows (events + notes) matching filters, in SQL."""
        feed = self._feed_union(search, bounds)
        return int(self._db.scalar(select(func.count()).select_from(feed)) or 0)

    def list_feed_page(
        self,
        *,
        search: str | None,
        bounds: DateTimeBounds,
        offset: int,
        limit: int,
    ) -> list[FeedRow]:
        """
        Return one page of merged feed items ordered by sort time descending.

        Pagination happens in SQL (UNION ALL ... ORDER BY sort_ts DESC, id LIMIT/OFFSET);
        only the page's rows are then loaded by id (one IN query per kind).
        """
        feed = self._feed_union(search, bounds)
        page_stmt = (
            select(feed.c.id, feed.c.kind)
            .order_by(feed.c.sort_ts.desc(), feed.c.id.asc())
            .offset(offset)
            .limit(limit)
        )
        page = [(row.id, row.kind) for row in self._db.execute(page_stmt)]
        event_ids = [row_id for row_id, kind in page if kind == "event"]
        note_ids = [row_id for row_id, kind in page if kind == "note"]

        events: dict[uuid.UUID, CalendarEvent] = {}
        if event_ids:
            stmt = select(CalendarEvent).where(CalendarEvent.id.in_(event_ids))
            events = {item.id: item for item in self._db.scalars(stmt)}
        notes: dict[uuid.UUID, CalendarNote] = {}
        if note_ids:
            stmt = select(CalendarNote).where(CalendarNote.id.in_(note_ids))
            notes = {item.id: item for item in self._db.scalars(stmt)}

        rows: list[FeedRow] = []
        for row_id, kind in page:
            obj = events.get(row_id) if kind == "event" else notes.get(row_id)
            if obj is not None:
                rows.append((kind, obj))
        return rows

    # ------------------------------------------------------------ historical

    def list_historical_activities(
        self,
        *,
        range_start: date | None,
        range_end: date | None,
        search: str | None,
        offset: int,
        limit: int,
    ) -> tuple[list[Activity], int]:
        """
        Paginated active activities for the historical week-calendar view.

        Filter, sort and the displayed ``date`` all use
        ``COALESCE(scheduled_date, end_date)``. Results are team-wide (all marketing
        team members' activities), like the rest of the shared calendar.
        """
        activity_date = historical_activity_date()
        filters = [Activity.is_active.is_(True)]
        if range_start is not None:
            filters.append(activity_date >= range_start)
        if range_end is not None:
            filters.append(activity_date <= range_end)
        if search and search.strip():
            pattern = like_contains_pattern(search)
            filters.append(
                or_(
                    Activity.activity_name.ilike(pattern, escape=LIKE_ESCAPE_CHAR),
                    Activity.event_title.ilike(pattern, escape=LIKE_ESCAPE_CHAR),
                    Activity.description.ilike(pattern, escape=LIKE_ESCAPE_CHAR),
                    Activity.campaign_code.ilike(pattern, escape=LIKE_ESCAPE_CHAR),
                )
            )
        total = int(
            self._db.scalar(select(func.count()).select_from(Activity).where(*filters)) or 0
        )
        stmt = (
            select(Activity)
            .where(*filters)
            .order_by(activity_date.desc(), Activity.id.asc())
            .offset(offset)
            .limit(limit)
        )
        return list(self._db.scalars(stmt).all()), total
