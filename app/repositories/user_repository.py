"""User persistence queries."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    """Data access for users."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        """Load a user by primary key."""
        return self._db.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        """Load a user by email address."""
        stmt = select(User).where(User.email == email)
        return self._db.scalars(stmt).first()

    def email_taken_by_other(self, user_id: uuid.UUID, email: str) -> bool:
        """Return True when another active user already uses the email."""
        stmt = select(User.id).where(User.email == email, User.id != user_id)
        return self._db.scalars(stmt).first() is not None

    def save(self, user: User) -> User:
        """Persist user changes."""
        self._db.add(user)
        self._db.commit()
        self._db.refresh(user)
        return user