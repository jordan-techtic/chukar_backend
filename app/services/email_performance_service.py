"""Email performance metrics service."""

from __future__ import annotations

from app.clients.google_analytics_client import GoogleAnalyticsClient
from app.schemas.marketing_metrics import EmailPerformanceData


class EmailPerformanceService:
    """Fetches email performance for the annual calendar analytics panel."""

    def __init__(self, analytics_client: GoogleAnalyticsClient | None = None) -> None:
        self._analytics = analytics_client or GoogleAnalyticsClient()

    def get_metrics(self, *, year: int, campaign_code: str | None) -> EmailPerformanceData:
        """Return opens, clicks, conversions, and revenue."""
        raw = self._analytics.get_email_metrics(year=year, campaign_code=campaign_code)
        return EmailPerformanceData(
            opens=int(raw["opens"]),
            clicks=int(raw["clicks"]),
            conversions=int(raw["conversions"]),
            revenue=str(raw["revenue"]),
        )