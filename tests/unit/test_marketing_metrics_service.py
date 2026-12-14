"""MarketingMetricsService: null metrics + data_source_status, never fake zeros or raise."""

from unittest.mock import MagicMock

import pytest

from app.clients.errors import (
    IntegrationHTTPError,
    IntegrationNotConfigured,
    IntegrationTimeout,
)
from app.clients.klaviyo_client import (
    AudienceBreakdownMetrics,
    EmailPerformanceMetrics,
    KlaviyoClient,
)
from app.schemas.marketing_metrics import AudienceBreakdownQuery, EmailPerformanceQuery
from app.services.marketing_metrics_service import MarketingMetricsService


def _service(klaviyo: MagicMock) -> MarketingMetricsService:
    return MarketingMetricsService(klaviyo_client=klaviyo)


def test_email_performance_ok() -> None:
    klaviyo = MagicMock(spec=KlaviyoClient)
    klaviyo.fetch_email_performance.return_value = EmailPerformanceMetrics(
        opens=1, clicks=2, conversions=3, revenue="4.00"
    )
    data = _service(klaviyo).get_email_performance(EmailPerformanceQuery(year=2023))
    assert data.data_source_status == "ok"
    assert (data.opens, data.clicks, data.conversions, data.revenue) == (1, 2, 3, "4.00")


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (IntegrationNotConfigured("klaviyo", "KLAVIYO_API_KEY"), "not_configured"),
        (IntegrationHTTPError("klaviyo", 503, "down"), "error"),
        (IntegrationTimeout("klaviyo", "slow"), "error"),
    ],
)
def test_email_performance_failures_are_null_not_zero(error: Exception, status: str) -> None:
    klaviyo = MagicMock(spec=KlaviyoClient)
    klaviyo.fetch_email_performance.side_effect = error
    data = _service(klaviyo).get_email_performance(EmailPerformanceQuery(year=2023))
    assert data.data_source_status == status
    assert data.opens is None and data.revenue is None


def test_email_performance_unknown_campaign_is_not_found() -> None:
    klaviyo = MagicMock(spec=KlaviyoClient)
    klaviyo.fetch_email_performance.return_value = None
    data = _service(klaviyo).get_email_performance(
        EmailPerformanceQuery(year=2023, campaign_code="NOPE")
    )
    assert data.data_source_status == "not_found"
    assert data.clicks is None


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (IntegrationNotConfigured("klaviyo", "KLAVIYO_API_KEY"), "not_configured"),
        (IntegrationHTTPError("klaviyo", 429, "slow down"), "error"),
    ],
)
def test_audience_breakdown_failures_are_null(error: Exception, status: str) -> None:
    klaviyo = MagicMock(spec=KlaviyoClient)
    klaviyo.fetch_audience_breakdown.side_effect = error
    data = _service(klaviyo).get_audience_breakdown(AudienceBreakdownQuery(campaign_code="C1"))
    assert data.data_source_status == status
    assert data.total_recipients is None and data.bounced is None


def test_audience_breakdown_ok() -> None:
    klaviyo = MagicMock(spec=KlaviyoClient)
    klaviyo.fetch_audience_breakdown.return_value = AudienceBreakdownMetrics(
        total_recipients=10, bounced=1, unsubscribed=0
    )
    data = _service(klaviyo).get_audience_breakdown(AudienceBreakdownQuery(campaign_code="C1"))
    assert data.data_source_status == "ok"
    assert data.unsubscribed == 0
