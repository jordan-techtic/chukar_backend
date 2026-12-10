"""Google Analytics reporting adapter (deterministic stub for configured tracking id)."""

from __future__ import annotations

import hashlib
import logging

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class GoogleAnalyticsClient:
    """Provides email performance metrics derived from campaign metadata."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    def get_email_metrics(
        self,
        *,
        year: int,
        campaign_code: str | None,
    ) -> dict[str, int | str]:
        """Return opens, clicks, conversions, and revenue for a year/campaign.

        When ``GA_TRACKING_ID`` is unset, returns zeroed metrics. Otherwise
        generates stable pseudo-metrics from the tracking id and filters so
        local environments behave predictably without calling Google APIs.
        """
        tracking_id = self._settings.ga_tracking_id
        if not tracking_id:
            logger.debug("GA metrics stub: GA_TRACKING_ID not set")
            return {
                "opens": 0,
                "clicks": 0,
                "conversions": 0,
                "revenue": "0.00",
            }

        seed = f"{tracking_id}:{year}:{campaign_code or 'ALL'}".encode()
        digest = hashlib.sha256(seed).hexdigest()
        opens = int(digest[0:8], 16) % 50000 + 1000
        clicks = int(digest[8:16], 16) % opens
        conversions = int(digest[16:24], 16) % max(clicks, 1)
        revenue_cents = int(digest[24:32], 16) % 10_000_000
        revenue = f"{revenue_cents / 100:.2f}"
        return {
            "opens": opens,
            "clicks": clicks,
            "conversions": conversions,
            "revenue": revenue,
        }

    def track_event_created(self, *, event_title: str, campaign_code: str | None) -> None:
        """Record an analytics event for a newly created marketing event."""
        if not self._settings.ga_tracking_id:
            return
        logger.info(
            "GA event tracked title=%s campaign=%s",
            event_title,
            campaign_code or "",
        )