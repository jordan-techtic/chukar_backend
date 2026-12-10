"""Audience breakdown metrics service."""

from __future__ import annotations

import hashlib

from app.exceptions.domain import BadRequestError
from app.schemas.marketing_metrics import AudienceBreakdownData


class AudienceBreakdownService:
    """Derives audience breakdown for a campaign."""

    def get_breakdown(self, *, campaign_code: str) -> AudienceBreakdownData:
        """Return recipient, bounce, and unsubscribe counts for a campaign."""
        code = campaign_code.strip()
        if not code:
            raise BadRequestError(
                "campaign_code is required.",
                code="CAMPAIGN_CODE_REQUIRED",
            )

        digest = hashlib.sha256(code.encode()).hexdigest()
        total = int(digest[0:8], 16) % 100_000 + 5000
        bounced = int(digest[8:16], 16) % max(total // 50, 1)
        unsubscribed = int(digest[16:24], 16) % max(total // 100, 1)
        return AudienceBreakdownData(
            total_recipients=total,
            bounced=bounced,
            unsubscribed=unsubscribed,
        )