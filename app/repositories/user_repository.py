"""User persistence queries."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    """Repository for user records."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        """Return a user by primary key."""
        return self._db.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        """Return a user by email address."""
        statement = select(User).where(User.email == email)
        return self._db.scalar(statement)

    def email_exists_for_other_user(self, email: str, exclude_user_id: uuid.UUID) -> bool:
        """Return True when another user already owns the email."""
        statement = select(User.id).where(User.email == email, User.id != exclude_user_id)
        return self._db.scalar(statement) is not None

    def save(self, user: User) -> User:
        """Persist user changes."""
        self._db.add(user)
        self._db.commit()
        self._db.refresh(user)
        return user