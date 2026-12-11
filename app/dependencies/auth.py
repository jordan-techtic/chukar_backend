"""Authentication and authorization dependencies (local JWT — not an external IdP)."""

import uuid
from collections.abc import Callable
from typing import Annotated, Any

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.db.session import get_db
from app.exceptions.domain import ForbiddenError, UnauthorizedError
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.auth import AuthenticatedPrincipal

_bearer = HTTPBearer(auto_error=False)


def get_token_payload(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> dict[str, Any]:
    """Decode bearer token or raise unauthorized."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Missing or invalid authorization header.")
    try:
        return decode_token(credentials.credentials)
    except JWTError as exc:
        raise UnauthorizedError("Invalid access token.") from exc


def get_current_principal(
    payload: Annotated[dict[str, Any], Depends(get_token_payload)],
) -> AuthenticatedPrincipal:
    """Return the authenticated principal from JWT claims."""
    subject = payload.get("sub")
    if not subject:
        raise UnauthorizedError("Invalid access token subject.")
    try:
        user_id = uuid.UUID(str(subject))
    except ValueError as exc:
        raise UnauthorizedError("Invalid access token subject.") from exc
    return AuthenticatedPrincipal(user_id=user_id, token_type=str(payload.get("type", "access")))


def get_current_user(
    principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Load the authenticated user from the database."""
    user = UserRepository(db).get_by_id(principal.user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("User account is not active.")
    return user


def require_role(*allowed_roles: UserRole) -> Callable[..., User]:
    """Factory dependency enforcing one of the given roles."""

    allowed_values = {role.value for role in allowed_roles}

    def _dependency(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.role not in allowed_values:
            raise ForbiddenError("Forbidden for this role.")
        return user

    return _dependency


def require_roles(*allowed_roles: str) -> Callable[..., AuthenticatedPrincipal]:
    """Legacy principal-only role check (prefer require_role with User)."""

    def _dependency(
        principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
        db: Annotated[Session, Depends(get_db)],
    ) -> AuthenticatedPrincipal:
        if not allowed_roles:
            return principal
        user = UserRepository(db).get_by_id(principal.user_id)
        if user is None or user.role not in allowed_roles:
            raise ForbiddenError("Forbidden for this role.")
        return AuthenticatedPrincipal(
            user_id=principal.user_id,
            token_type=principal.token_type,
            role=user.role if user else None,
        )

    return _dependency