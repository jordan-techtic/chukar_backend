"""Shared HTTP plumbing for integration clients: timeouts, bounded retries, typed errors."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

import httpx

from app.clients.errors import IntegrationHTTPError, IntegrationTimeout
from app.core.config import Settings

logger = logging.getLogger(__name__)

RETRYABLE_STATUS_CODES: frozenset[int] = frozenset({429, 500, 502, 503, 504})
_MAX_RETRY_AFTER_SECONDS = 10.0


def build_timeout(settings: Settings) -> httpx.Timeout:
    """Explicit connect/read timeouts from settings (never httpx's implicit default)."""
    return httpx.Timeout(
        connect=settings.integration_connect_timeout_seconds,
        read=settings.integration_read_timeout_seconds,
        write=settings.integration_read_timeout_seconds,
        pool=settings.integration_connect_timeout_seconds,
    )


def mask_email(email: str | None) -> str:
    """Mask an email for logs: ``jane.doe@example.com`` -> ``j***@example.com``."""
    if not email or "@" not in email:
        return "***"
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}"


def _retry_delay(response: httpx.Response | None, attempt: int, base: float) -> float:
    if response is not None:
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                return min(max(float(retry_after), 0.0), _MAX_RETRY_AFTER_SECONDS)
            except ValueError:
                pass
    return base * (2**attempt)


def request_with_retries(
    client: httpx.Client,
    method: str,
    url: str,
    *,
    integration: str,
    max_retries: int,
    backoff_seconds: float,
    sleep: Callable[[float], None] = time.sleep,
    **kwargs: Any,
) -> httpx.Response:
    """
    Send a request, retrying 429/5xx and transport timeouts at most ``max_retries`` times.

    Returns the 2xx response. Raises IntegrationHTTPError for non-2xx (after retries for
    retryable codes, immediately for other 4xx) and IntegrationTimeout for timeouts or
    connection failures that persist through the retries.
    """
    attempt = 0
    while True:
        response: httpx.Response | None = None
        try:
            response = client.request(method, url, **kwargs)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            if attempt >= max_retries:
                raise IntegrationTimeout(
                    integration,
                    f"{type(exc).__name__} after {attempt + 1} attempt(s)",
                ) from exc
            logger.warning(
                "%s %s %s failed (%s); retrying (%d/%d)",
                integration,
                method,
                url,
                type(exc).__name__,
                attempt + 1,
                max_retries,
            )
        else:
            if response.is_success:
                return response
            if response.status_code not in RETRYABLE_STATUS_CODES or attempt >= max_retries:
                raise IntegrationHTTPError(
                    integration,
                    response.status_code,
                    _short_body(response),
                )
            logger.warning(
                "%s %s %s returned %d; retrying (%d/%d)",
                integration,
                method,
                url,
                response.status_code,
                attempt + 1,
                max_retries,
            )
        sleep(_retry_delay(response, attempt, backoff_seconds))
        attempt += 1


def _short_body(response: httpx.Response) -> str:
    try:
        text = response.text
    except Exception:  # pragma: no cover - defensive
        return "<unreadable body>"
    return text[:300]
