"""SendGrid email API adapter."""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class SendGridClient:
    """Thin wrapper around SendGrid mail send API."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    def send_event_notification(
        self,
        *,
        to_email: str,
        subject: str,
        html_content: str,
    ) -> None:
        """Send a marketing event notification email.

        No-ops when ``SENDGRID_API_KEY`` is not configured (local/dev).
        """
        api_key = self._settings.sendgrid_api_key
        if not api_key:
            logger.debug("SendGrid skipped: SENDGRID_API_KEY not set")
            return

        payload = {
            "personalizations": [{"to": [{"email": to_email}]}],
            "from": {"email": self._settings.sendgrid_from_email},
            "subject": subject,
            "content": [{"type": "text/html", "value": html_content}],
        }
        request = urllib.request.Request(
            "https://api.sendgrid.com/v3/mail/send",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                if response.status >= 400:
                    logger.warning("SendGrid returned status %s", response.status)
        except urllib.error.URLError as exc:
            logger.warning("SendGrid request failed: %s", exc)