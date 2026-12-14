"""Authorization for /api/v1/infrastructure/* routes (CF-287).

There is no unauthenticated mode in any environment:

* ``X-Infrastructure-Api-Key`` must match ``INFRASTRUCTURE_API_KEY`` (constant-time compare).
  If the setting is unset, API-key access is simply unavailable.
* For object upload/download, an active ``marketing-team-member`` JWT is also accepted.
"""

import secrets
from typing import Annotated

from fastapi import Depends, Security
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.dependencies.auth import get_current_principal, get_current_user, get_token_payload
from app.exceptions.domain import ForbiddenError, UnauthorizedError
from app.models.user import UserRole

MIN_API_KEY_LENGTH = 32

infrastructure_api_key_header = APIKeyHeader(
    name="X-Infrastructure-Api-Key",
    auto_error=False,
    description="Operator key (INFRASTRUCTURE_API_KEY).",
)
_bearer = HTTPBearer(auto_error=False)


def _api_key_valid(provided: str, settings: Settings) -> bool:
    configured = (settings.infrastructure_api_key or "").strip()
    if len(configured) < MIN_API_KEY_LENGTH:
        return False
    return secrets.compare_digest(provided.strip().encode("utf-8"), configured.encode("utf-8"))


def require_infrastructure_operator(
    settings: Annotated[Settings, Depends(get_settings)],
    api_key: Annotated[str | None, Security(infrastructure_api_key_header)] = None,
) -> None:
    """Allow only callers presenting a valid infrastructure API key."""
    if not api_key or not _api_key_valid(api_key, settings):
        raise UnauthorizedError("Valid infrastructure API key required.")


def require_storage_access(
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
    api_key: Annotated[str | None, Security(infrastructure_api_key_header)] = None,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)] = None,
) -> None:
    """Allow a valid infrastructure API key, or an active Marketing Team Member JWT."""
    if api_key:
        if _api_key_valid(api_key, settings):
            return
        raise UnauthorizedError("Invalid infrastructure API key.")
    if credentials is None:
        raise UnauthorizedError("Authentication required.")
    user = get_current_user(get_current_principal(get_token_payload(credentials)), db)
    if user.role != UserRole.MARKETING_TEAM_MEMBER.value:
        raise ForbiddenError("Forbidden for this role.")
