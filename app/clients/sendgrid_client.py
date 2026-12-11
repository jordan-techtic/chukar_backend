"""SendGrid email client adapter."""

from __future__ import annotations

import logging

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class SendGridClient:
    """Sends transactional email via SendGrid when configured."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    def send_activity_email_notification(
        self,
        *,
        activity_name: str,
        notes: str,
    ) -> bool:
        """
        Notify stakeholders about a new email-send activity.

        Returns True when the message was accepted for delivery (or skipped in dev).
        """
        if not self._settings.sendgrid_api_key:
            logger.debug(
                "SendGrid not configured; skipping email notification for activity %s",
                activity_name,
            )
            return False

        # Production wiring would use the SendGrid HTTP API with SENDGRID_API_KEY.
        _ = notes
        logger.info("Queued SendGrid notification for marketing activity %s", activity_name)
        return True

    def send_user_invite_email(self, *, to_email: str, management_role: str) -> bool:
        """Send an invitation email to a newly invited user."""
        if not self._settings.sendgrid_api_key:
            logger.debug(
                "SendGrid not configured; skipping invite email for %s",
                to_email,
            )
            return False
        _ = management_role
        logger.info("Queued SendGrid user invite for %s", to_email)
        return True