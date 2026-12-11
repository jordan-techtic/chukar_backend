"""Marketing metrics use cases (email performance, audience breakdown)."""

from app.clients.klaviyo_client import KlaviyoClient
from app.schemas.marketing_metrics import (
    AudienceBreakdownData,
    AudienceBreakdownQuery,
    EmailPerformanceData,
    EmailPerformanceQuery,
)


class MarketingMetricsService:
    """Fetches marketing analytics via the Klaviyo client adapter."""

    def __init__(self, klaviyo_client: KlaviyoClient | None = None) -> None:
        self._klaviyo = klaviyo_client or KlaviyoClient()

    def get_email_performance(self, query: EmailPerformanceQuery) -> EmailPerformanceData:
        """Return email performance metrics for a year and optional campaign."""
        metrics = self._klaviyo.fetch_email_performance(
            year=query.resolved_year(),
            campaign_code=query.campaign_code,
        )
        return EmailPerformanceData(
            opens=metrics.opens,
            clicks=metrics.clicks,
            conversions=metrics.conversions,
            revenue=metrics.revenue,
        )

    def get_audience_breakdown(self, query: AudienceBreakdownQuery) -> AudienceBreakdownData:
        """Return audience breakdown metrics for a campaign code."""
        metrics = self._klaviyo.fetch_audience_breakdown(campaign_code=query.campaign_code)
        return AudienceBreakdownData(
            total_recipients=metrics.total_recipients,
            bounced=metrics.bounced,
            unsubscribed=metrics.unsubscribed,
        )