"""Unified marketing calendar feed business logic."""

from app.models.calendar_event import CalendarEvent
from app.models.calendar_note import CalendarNote
from app.repositories.marketing_calendar_repository import MarketingCalendarRepository
from app.schemas.marketing_calendar import CalendarFeedEventData, CalendarListQuery


class MarketingCalendarService:
    """Builds paginated calendar feeds from events and notes."""

    def __init__(self, calendar_repository: MarketingCalendarRepository) -> None:
        self._calendar = calendar_repository

    def list_calendar(self, query: CalendarListQuery) -> tuple[list[CalendarFeedEventData], int]:
        """Return paginated unified calendar feed rows and total count."""
        range_start, range_end = query.parsed_range()
        total = self._calendar.count_feed(
            search=query.search,
            range_start=range_start,
            range_end=range_end,
        )
        merged = self._calendar.list_feed_page(
            search=query.search,
            range_start=range_start,
            range_end=range_end,
            offset=query.offset,
            limit=query.limit,
        )
        rows: list[CalendarFeedEventData] = []
        for kind, obj in merged:
            if kind == "event":
                assert isinstance(obj, CalendarEvent)
                rows.append(CalendarFeedEventData.from_event(obj))
            else:
                assert isinstance(obj, CalendarNote)
                rows.append(CalendarFeedEventData.from_note(obj))
        return rows, total