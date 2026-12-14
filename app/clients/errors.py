"""Typed errors raised by third-party integration clients."""

from __future__ import annotations


class IntegrationError(Exception):
    """Base error for third-party integrations (SendGrid, Klaviyo, ...)."""

    def __init__(self, integration: str, message: str) -> None:
        super().__init__(f"{integration}: {message}")
        self.integration = integration
        self.message = message


class IntegrationNotConfigured(IntegrationError):
    """The integration has no credentials/settings; nothing was sent or fetched."""

    def __init__(self, integration: str, missing: str) -> None:
        super().__init__(integration, f"not configured ({missing} is not set)")
        self.missing = missing


class IntegrationTimeout(IntegrationError):
    """The vendor did not answer within the configured timeouts (after retries)."""


class IntegrationHTTPError(IntegrationError):
    """The vendor answered with a non-success status (after retries where applicable)."""

    def __init__(self, integration: str, status_code: int, message: str) -> None:
        super().__init__(integration, f"HTTP {status_code}: {message}")
        self.status_code = status_code


class IntegrationResponseError(IntegrationError):
    """The vendor answered 2xx but the payload could not be interpreted."""
