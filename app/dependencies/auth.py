"""Authentication and authorization dependencies."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy.orm import Session

from app.core.security import get_token_subject
from app.db.session import get_db
from app.exceptions.domain import ForbiddenError, UnauthorizedError
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user_optional(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User | None:
    """Return the authenticated user when a valid bearer token is supplied."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        return None
    try:
        subject = get_token_subject(credentials.credentials)
        user_id = uuid.UUID(subject)
    except (JWTError, ValueError):
        raise UnauthorizedError("Invalid access token.") from None

    user = UserRepository(db).get_by_id(user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("User account is not active.")
    return user


def get_current_user(
    user: Annotated[User | None, Depends(get_current_user_optional)],
) -> User:
    """Require an authenticated user."""
    if user is None:
        raise UnauthorizedError()
    return user


def require_role(required_role: UserRole) -> Callable[..., User]:
    """Build a dependency that enforces a specific user role."""

    def _dependency(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.role != required_role:
            raise ForbiddenError()
        return user

    return _dependency