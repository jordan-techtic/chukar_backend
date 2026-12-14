"""Unit tests for marketing calendar service historical view."""

from datetime import date
from unittest.mock import MagicMock

from app.clients.klaviyo_client import EmailPerformanceMetrics
from app.models.activity import Activity
from app.repositories.activity_repository import ActivityRepository
from app.repositories.marketing_calendar_repository import MarketingCalendarRepository
from app.schemas.marketing_calendar import CalendarListQuery
from app.services.marketing_calendar_service import MarketingCalendarService


def test_list_historical_activities_maps_financial_metric() -> None:
    """Historical activities include formatted Klaviyo revenue."""
    activity = Activity(
        activity_name="Promo",
        date_range="Sep",
        event_title="Promo",
        event_subtitle="Subtitle",
        activity_type="Email send",
        description="Notes",
        end_date=date(2023, 9, 2),
        campaign_code="C9-M2-Y23",
        is_active=True,
    )

    activity_repo = MagicMock(spec=ActivityRepository)
    activity_repo.list_historical.return_value = ([activity], 1)

    klaviyo = MagicMock()
    klaviyo.fetch_email_performance.return_value = EmailPerformanceMetrics(
        opens=1,
        clicks=1,
        conversions=1,
        revenue="4983.12",
    )

    service = MarketingCalendarService(
        MagicMock(spec=MarketingCalendarRepository),
        activity_repo,
        klaviyo_client=klaviyo,
    )

    rows, total = service.list_historical_activities(
        CalendarListQuery(
            view="historical",
            start_date="2023-09-01",
            end_date="2023-09-30",
            page=1,
            limit=20,
        )
    )
    assert total == 1
    assert rows[0].name == "Promo"
    assert rows[0].date == "2023-09-02"
    assert rows[0].financial_metric == "$4,983.12"