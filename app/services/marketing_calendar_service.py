"""Unified marketing calendar feed business logic."""

import logging
from collections import defaultdict
from decimal import Decimal

from app.clients.errors import IntegrationError, IntegrationNotConfigured
from app.clients.klaviyo_client import KlaviyoClient
from app.models.activity import Activity
from app.models.calendar_event import CalendarEvent
from app.models.calendar_note import CalendarNote
from app.repositories.marketing_calendar_repository import MarketingCalendarRepository
from app.schemas.marketing_calendar import (
    CalendarFeedEventData,
    CalendarListQuery,
    HistoricalActivityData,
)
from app.utils.currency_format import format_usd_currency

logger = logging.getLogger(__name__)


class MarketingCalendarService:
    """Builds paginated calendar feeds and historical activity views."""

    def __init__(
        self,
        calendar_repository: MarketingCalendarRepository,
        klaviyo_client: KlaviyoClient | None = None,
    ) -> None:
        self._calendar = calendar_repository
        self._klaviyo = klaviyo_client or KlaviyoClient()

    def list_calendar(self, query: CalendarListQuery) -> tuple[list[CalendarFeedEventData], int]:
        """Return paginated unified calendar feed rows and total count."""
        bounds = query.parsed_bounds()
        total = self._calendar.count_feed(search=query.search, bounds=bounds)
        merged = self._calendar.list_feed_page(
            search=query.search,
            bounds=bounds,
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
    ) -> tuple[list[HistoricalActivityData], int, str]:
        """
        Return (rows, total, data_source_status) for the historical view.

        Revenue is looked up in Klaviyo in one batch per calendar year present on the page
        (never per row); rows without a campaign_code are skipped. When Klaviyo is not
        configured or fails, ``financial_metric`` is null and the status says why.
        """
        range_start, range_end = query.parsed_activity_date_range()
        activities, total = self._calendar.list_historical_activities(
            range_start=range_start,
            range_end=range_end,
            search=query.search,
            offset=query.offset,
            limit=query.limit,
        )
        revenue, page_status = self._lookup_revenue(activities)

        rows: list[HistoricalActivityData] = []
        for activity in activities:
            code = (activity.campaign_code or "").strip()
            if not code:
                metric, row_status = None, "no_campaign_code"
            elif page_status != "ok":
                metric, row_status = None, page_status
            elif code in revenue:
                metric, row_status = format_usd_currency(revenue[code]), "ok"
            else:
                metric, row_status = None, "not_found"
            rows.append(
                HistoricalActivityData.from_activity(
                    activity,
                    financial_metric=metric,
                    data_source_status=row_status,
                )
            )
        return rows, total, page_status

    def _lookup_revenue(self, activities: list[Activity]) -> tuple[dict[str, Decimal], str]:
        codes_by_year: dict[int, set[str]] = defaultdict(set)
        for activity in activities:
            code = (activity.campaign_code or "").strip()
            if code:
                activity_date = activity.scheduled_date or activity.end_date
                codes_by_year[activity_date.year].add(code)
        if not codes_by_year:
            return {}, "ok"
        revenue: dict[str, Decimal] = {}
        try:
            for year, codes in sorted(codes_by_year.items()):
                revenue.update(self._klaviyo.fetch_campaign_revenue(sorted(codes), year=year))
        except IntegrationNotConfigured:
            return {}, "not_configured"
        except IntegrationError as exc:
            logger.warning("Klaviyo revenue lookup failed for historical view: %s", exc)
            return {}, "error"
        return revenue, "ok"
