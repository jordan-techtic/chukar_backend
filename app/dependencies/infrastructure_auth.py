"""Authentication for infrastructure operator routes (object storage, etc.)."""

import secrets
from typing import Annotated

from fastapi import Depends, Security
from fastapi.security import APIKeyHeader

from app.core.config import Settings, get_settings

infrastructure_api_key_header = APIKeyHeader(
    name="X-Infrastructure-Api-Key",
    auto_error=False,
    description="Operator API key (INFRASTRUCTURE_API_KEY). Required in production.",
)
from app.exceptions.domain import ForbiddenError, UnauthorizedError


def require_infrastructure_operator(
    settings: Annotated[Settings, Depends(get_settings)],
    api_key: Annotated[str | None, Security(infrastructure_api_key_header)] = None,
) -> None:
    """
    Verify the caller may access infrastructure operator HTTP routes.

    When ``INFRASTRUCTURE_API_KEY`` is set, requests must include a matching
    ``X-Infrastructure-Api-Key`` header. In production the key is mandatory;
    without it routes respond with 403.
    """
    configured = settings.infrastructure_api_key
    configured_key = configured.strip() if configured and configured.strip() else None

    if configured_key is None:
        if settings.is_production:
            raise ForbiddenError(
                "Infrastructure operator routes are disabled without INFRASTRUCTURE_API_KEY.",
            )
        return None

    if api_key is None or not api_key.strip():
        raise UnauthorizedError("Infrastructure API key required.")

    if not secrets.compare_digest(api_key.strip(), configured_key):
        raise UnauthorizedError("Invalid infrastructure API key.")

    return None