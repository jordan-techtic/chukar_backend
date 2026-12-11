"""Unified marketing calendar feed business logic."""

from app.clients.klaviyo_client import KlaviyoClient
from app.models.calendar_event import CalendarEvent
from app.models.calendar_note import CalendarNote
from app.repositories.activity_repository import ActivityRepository
from app.repositories.marketing_calendar_repository import MarketingCalendarRepository
from app.schemas.marketing_calendar import (
    CalendarFeedEventData,
    CalendarListQuery,
    HistoricalActivityData,
)
from app.utils.currency_format import format_usd_currency


class MarketingCalendarService:
    """Builds paginated calendar feeds and historical activity views."""

    def __init__(
        self,
        calendar_repository: MarketingCalendarRepository,
        activity_repository: ActivityRepository | None = None,
        klaviyo_client: KlaviyoClient | None = None,
    ) -> None:
        self._calendar = calendar_repository
        self._activities = activity_repository
        self._klaviyo = klaviyo_client or KlaviyoClient()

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

    def list_historical_activities(
        self,
        query: CalendarListQuery,
    ) -> tuple[list[HistoricalActivityData], int]:
        """Return paginated historical activities with Klaviyo revenue metrics."""
        if self._activities is None:
            raise RuntimeError("Activity repository is required for historical calendar view.")

        range_start, range_end = query.parsed_activity_date_range()
        activities, total = self._activities.list_historical(
            range_start=range_start,
            range_end=range_end,
            offset=query.offset,
            limit=query.limit,
        )

        rows: list[HistoricalActivityData] = []
        for activity in activities:
            activity_date = activity.scheduled_date or activity.end_date
            metrics = self._klaviyo.fetch_email_performance(
                year=activity_date.year,
                campaign_code=activity.campaign_code,
            )
            financial_metric = format_usd_currency(metrics.revenue)
            rows.append(
                HistoricalActivityData.from_activity(
                    activity,
                    financial_metric=financial_metric,
                )
            )
        return rows, total