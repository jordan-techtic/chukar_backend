"""Authentication and authorization dependencies."""

import uuid
from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.db.session import get_db
from app.exceptions.domain import ForbiddenError, UnauthorizedError
from app.models.user import User
from app.repositories.user_repository import UserRepository

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user_optional(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User | None:
    """Return the authenticated user when a valid bearer token is supplied."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        return None
    payload = decode_token(credentials.credentials)
    subject = payload.get("sub")
    if not subject:
        raise UnauthorizedError("Invalid access token.")
    try:
        user_id = uuid.UUID(str(subject))
    except ValueError as exc:
        raise UnauthorizedError("Invalid access token subject.") from exc
    user = UserRepository(db).get_by_id(user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("User account is not active.")
    return user


def get_current_user(
    user: Annotated[User | None, Depends(get_current_user_optional)],
) -> User:
    """Require an authenticated user."""
    if user is None:
        raise UnauthorizedError("Authentication required.")
    return user


def require_role(required_role: str) -> Callable[..., User]:
    """Build a dependency that enforces a specific user role."""

    def _dependency(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.role != required_role:
            raise ForbiddenError("You do not have permission to perform this action.")
        return user

    return _dependency