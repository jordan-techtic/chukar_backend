"""Marketing metrics use cases (email performance, audience breakdown)."""

import logging

from app.clients.errors import IntegrationError, IntegrationNotConfigured
from app.clients.klaviyo_client import KlaviyoClient
from app.schemas.marketing_metrics import (
    AudienceBreakdownData,
    AudienceBreakdownQuery,
    EmailPerformanceData,
    EmailPerformanceQuery,
)

logger = logging.getLogger(__name__)


class MarketingMetricsService:
    """
    Fetches marketing analytics via the Klaviyo client adapter.

    Never fabricates numbers: when Klaviyo is not configured, fails, or does not know the
    campaign, metric values are null and ``data_source_status`` says why. Never raises
    for integration problems (the endpoint stays 200).
    """

    def __init__(self, klaviyo_client: KlaviyoClient | None = None) -> None:
        self._klaviyo = klaviyo_client or KlaviyoClient()

    def get_email_performance(self, query: EmailPerformanceQuery) -> EmailPerformanceData:
        """Return email performance metrics for a year and optional campaign."""
        try:
            metrics = self._klaviyo.fetch_email_performance(
                year=query.resolved_year(),
                campaign_code=query.campaign_code,
            )
        except IntegrationNotConfigured:
            return EmailPerformanceData(data_source_status="not_configured")
        except IntegrationError as exc:
            logger.warning("Klaviyo email performance lookup failed: %s", exc)
            return EmailPerformanceData(data_source_status="error")
        if metrics is None:
            return EmailPerformanceData(data_source_status="not_found")
        return EmailPerformanceData(
            opens=metrics.opens,
            clicks=metrics.clicks,
            conversions=metrics.conversions,
            revenue=metrics.revenue,
            data_source_status="ok",
        )

    def get_audience_breakdown(self, query: AudienceBreakdownQuery) -> AudienceBreakdownData:
        """Return audience breakdown metrics for a campaign code."""
        try:
            metrics = self._klaviyo.fetch_audience_breakdown(campaign_code=query.campaign_code)
        except IntegrationNotConfigured:
            return AudienceBreakdownData(data_source_status="not_configured")
        except IntegrationError as exc:
            logger.warning("Klaviyo audience breakdown lookup failed: %s", exc)
            return AudienceBreakdownData(data_source_status="error")
        if metrics is None:
            return AudienceBreakdownData(data_source_status="not_found")
        return AudienceBreakdownData(
            total_recipients=metrics.total_recipients,
            bounced=metrics.bounced,
            unsubscribed=metrics.unsubscribed,
            data_source_status="ok",
        )
