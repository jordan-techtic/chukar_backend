"""SendGrid email client adapter (SendGrid v3 ``POST /v3/mail/send``)."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from html import escape
from typing import Any

import httpx

from app.clients.errors import IntegrationNotConfigured
from app.clients.http import build_timeout, mask_email, request_with_retries
from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

INTEGRATION = "sendgrid"
MAIL_SEND_PATH = "/v3/mail/send"


class SendGridClient:
    """
    Sends transactional email through the SendGrid v3 HTTP API.

    Contract:
    - Not configured (no ``SENDGRID_API_KEY`` / ``SENDGRID_FROM_EMAIL`` / recipients):
      raises :class:`IntegrationNotConfigured`. Nothing is sent and success is never faked.
    - Accepted by SendGrid (HTTP 202): returns ``True``.
    - Hard failure (non-retryable 4xx, or 429/5xx/timeouts after bounded retries): raises
      :class:`~app.clients.errors.IntegrationHTTPError` / ``IntegrationTimeout``.
    Recipient addresses are masked in logs.
    """

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        http_client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._settings = settings or get_settings()
        self._http_client = http_client
        self._sleep = sleep

    @property
    def is_configured(self) -> bool:
        """True when an API key and sender address are set."""
        return bool(self._settings.sendgrid_api_key and self._settings.sendgrid_from_email)

    def _require_configured(self) -> None:
        if not self._settings.sendgrid_api_key:
            raise IntegrationNotConfigured(INTEGRATION, "SENDGRID_API_KEY")
        if not self._settings.sendgrid_from_email:
            raise IntegrationNotConfigured(INTEGRATION, "SENDGRID_FROM_EMAIL")

    def _client(self) -> httpx.Client:
        if self._http_client is not None:
            return self._http_client
        return httpx.Client(timeout=build_timeout(self._settings))

    def _send(
        self,
        *,
        to_emails: list[str],
        subject: str,
        text: str,
        html: str,
        category: str,
    ) -> bool:
        self._require_configured()
        payload: dict[str, Any] = {
            "personalizations": [{"to": [{"email": address} for address in to_emails]}],
            "from": {
                "email": self._settings.sendgrid_from_email,
                "name": self._settings.sendgrid_from_name,
            },
            "subject": subject,
            "content": [
                {"type": "text/plain", "value": text},
                {"type": "text/html", "value": html},
            ],
            "categories": [category],
        }
        url = self._settings.sendgrid_base_url.rstrip("/") + MAIL_SEND_PATH
        headers = {
            "Authorization": f"Bearer {self._settings.sendgrid_api_key}",
            "Content-Type": "application/json",
        }
        client = self._client()
        try:
            request_with_retries(
                client,
                "POST",
                url,
                integration=INTEGRATION,
                max_retries=self._settings.integration_max_retries,
                backoff_seconds=self._settings.integration_retry_backoff_seconds,
                sleep=self._sleep,
                json=payload,
                headers=headers,
                timeout=build_timeout(self._settings),
            )
        finally:
            if self._http_client is None:
                client.close()
        logger.info(
            "SendGrid accepted %s email for %s",
            category,
            ", ".join(mask_email(address) for address in to_emails),
        )
        return True

    def send_activity_email_notification(
        self,
        *,
        activity_name: str,
        notes: str,
    ) -> bool:
        """
        Notify stakeholders (``SENDGRID_ACTIVITY_NOTIFICATION_RECIPIENTS``) about a new
        email-send activity. Returns True when SendGrid accepted the message.
        """
        self._require_configured()
        raw = self._settings.sendgrid_activity_notification_recipients or ""
        recipients = [part.strip() for part in raw.split(",") if part.strip()]
        if not recipients:
            raise IntegrationNotConfigured(INTEGRATION, "SENDGRID_ACTIVITY_NOTIFICATION_RECIPIENTS")
        subject = f"New email-send activity: {activity_name}"
        return self._send(
            to_emails=recipients,
            subject=subject,
            text=f"A new email-send activity was scheduled: {activity_name}\n\n{notes}",
            html=(
                f"<p>A new email-send activity was scheduled: <strong>{escape(activity_name)}"
                f"</strong></p><p>{escape(notes)}</p>"
            ),
            category="activity-notification",
        )

    def send_user_invite_email(
        self,
        *,
        to_email: str,
        management_role: str,
        invite_url: str | None = None,
    ) -> bool:
        """
        Send an invitation email to a newly invited user.

        ``invite_url`` (optional) is the link the invitee follows to set a password.
        Returns True when SendGrid accepted the message.
        """
        link_text = f"\n\nAccept your invitation: {invite_url}" if invite_url else ""
        link_html = (
            f'<p><a href="{escape(invite_url, quote=True)}">Accept your invitation</a></p>'
            if invite_url
            else ""
        )
        return self._send(
            to_emails=[to_email],
            subject="You have been invited to the Marketing Calendar",
            text=(
                "You have been invited to the Marketing Calendar "
                f"with the role {management_role}.{link_text}"
            ),
            html=(
                "<p>You have been invited to the Marketing Calendar with the role "
                f"<strong>{escape(management_role)}</strong>.</p>{link_html}"
            ),
            category="user-invite",
        )
