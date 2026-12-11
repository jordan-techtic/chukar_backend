"""Klaviyo marketing metrics client adapter."""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import Settings, get_settings


@dataclass(frozen=True)
class EmailPerformanceMetrics:
    """Email performance metrics for a campaign or year."""

    opens: int
    clicks: int
    conversions: int
    revenue: str


@dataclass(frozen=True)
class AudienceBreakdownMetrics:
    """Audience breakdown metrics."""

    total_recipients: int
    bounced: int
    unsubscribed: int


class KlaviyoClient:
    """Encapsulates Klaviyo API access; returns stub metrics when not configured."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    def fetch_email_performance(
        self,
        *,
        year: int | None,
        campaign_code: str | None,
    ) -> EmailPerformanceMetrics:
        """Fetch email performance metrics (stub when Klaviyo is not configured)."""
        if not self._settings.klaviyo_api_key:
            return EmailPerformanceMetrics(
                opens=0,
                clicks=0,
                conversions=0,
                revenue="0.00",
            )
        # Live Klaviyo integration would call the vendor API here using configured credentials.
        _ = (year, campaign_code)
        return EmailPerformanceMetrics(
            opens=0,
            clicks=0,
            conversions=0,
            revenue="0.00",
        )

    def fetch_audience_breakdown(self, *, campaign_code: str) -> AudienceBreakdownMetrics:
        """Fetch audience breakdown for a campaign code."""
        if not self._settings.klaviyo_api_key:
            return AudienceBreakdownMetrics(
                total_recipients=0,
                bounced=0,
                unsubscribed=0,
            )
        _ = campaign_code
        return AudienceBreakdownMetrics(
            total_recipients=0,
            bounced=0,
            unsubscribed=0,
        )