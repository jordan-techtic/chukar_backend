"""Unit tests for marketing calendar service historical view."""

from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock

from app.clients.errors import IntegrationHTTPError, IntegrationNotConfigured
from app.models.activity import Activity
from app.repositories.marketing_calendar_repository import MarketingCalendarRepository
from app.schemas.marketing_calendar import CalendarListQuery
from app.services.marketing_calendar_service import MarketingCalendarService


def _activity(name: str, code: str | None, day: date) -> Activity:
    return Activity(
        activity_name=name,
        date_range="Sep",
        event_title=name,
        event_subtitle="Subtitle",
        activity_type="Email send",
        description="Notes",
        end_date=day,
        campaign_code=code,
        is_active=True,
    )


def _query() -> CalendarListQuery:
    return CalendarListQuery(
        view="historical",
        start_date="2023-09-01",
        end_date="2023-09-30",
        page=1,
        limit=20,
    )


def _service(activities: list[Activity], klaviyo: MagicMock) -> MarketingCalendarService:
    repo = MagicMock(spec=MarketingCalendarRepository)
    repo.list_historical_activities.return_value = (activities, len(activities))
    return MarketingCalendarService(repo, klaviyo_client=klaviyo)


def test_list_historical_activities_maps_financial_metric() -> None:
    """Historical activities include formatted Klaviyo revenue."""
    klaviyo = MagicMock()
    klaviyo.fetch_campaign_revenue.return_value = {"C9-M2-Y23": Decimal("4983.12")}
    service = _service([_activity("Promo", "C9-M2-Y23", date(2023, 9, 2))], klaviyo)

    rows, total, status = service.list_historical_activities(_query())
    assert total == 1
    assert status == "ok"
    assert rows[0].name == "Promo"
    assert rows[0].date == "2023-09-02"
    assert rows[0].financial_metric == "$4,983.12"
    assert rows[0].data_source_status == "ok"


def test_historical_revenue_is_batched_and_skips_rows_without_code() -> None:
    """One Klaviyo call per year for the whole page; rows without campaign_code are skipped."""
    klaviyo = MagicMock()
    klaviyo.fetch_campaign_revenue.return_value = {"A": Decimal("1"), "B": Decimal("2")}
    activities = [
        _activity("a", "A", date(2023, 9, 2)),
        _activity("b", "B", date(2023, 9, 3)),
        _activity("c", None, date(2023, 9, 4)),
        _activity("d", "UNKNOWN", date(2023, 9, 5)),
    ]
    rows, _total, status = _service(activities, klaviyo).list_historical_activities(_query())

    klaviyo.fetch_campaign_revenue.assert_called_once_with(["A", "B", "UNKNOWN"], year=2023)
    klaviyo.fetch_email_performance.assert_not_called()
    assert status == "ok"
    assert [row.financial_metric for row in rows] == ["$1.00", "$2.00", None, None]
    assert [row.data_source_status for row in rows] == ["ok", "ok", "no_campaign_code", "not_found"]


def test_historical_not_configured_returns_null_metric_not_zero() -> None:
    """Without Klaviyo credentials the metric is null (never a fake $0.00)."""
    klaviyo = MagicMock()
    klaviyo.fetch_campaign_revenue.side_effect = IntegrationNotConfigured(
        "klaviyo", "KLAVIYO_API_KEY"
    )
    rows, _total, status = _service(
        [_activity("Promo", "C1", date(2023, 9, 2))], klaviyo
    ).list_historical_activities(_query())
    assert status == "not_configured"
    assert rows[0].financial_metric is None
    assert rows[0].data_source_status == "not_configured"


def test_historical_klaviyo_error_returns_null_metric() -> None:
    """A Klaviyo failure degrades to null metrics with status error (no exception)."""
    klaviyo = MagicMock()
    klaviyo.fetch_campaign_revenue.side_effect = IntegrationHTTPError("klaviyo", 503, "down")
    rows, _total, status = _service(
        [_activity("Promo", "C1", date(2023, 9, 2))], klaviyo
    ).list_historical_activities(_query())
    assert status == "error"
    assert rows[0].financial_metric is None
