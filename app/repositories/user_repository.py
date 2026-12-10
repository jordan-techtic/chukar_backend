"""User persistence."""

from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    """Database access for users."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        """Return a user by primary key."""
        return self._db.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        """Return a user by email address."""
        stmt = select(User).where(User.email == email)
        return self._db.scalars(stmt).first()

    def add(self, user: User) -> User:
        """Persist a new user."""
        self._db.add(user)
        self._db.flush()
        self._db.refresh(user)
        return user

    def exists_by_email(self, email: str) -> bool:
        """Return whether a user with the email already exists."""
        stmt = select(func.count()).select_from(User).where(
            func.lower(User.email) == email.strip().lower(),
        )
        return (self._db.scalar(stmt) or 0) > 0

    def list_paginated(
        self,
        *,
        search: str | None,
        offset: int,
        limit: int,
    ) -> tuple[list[User], int]:
        """List users with optional email/name search."""
        filters = []
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    User.email.ilike(pattern),
                    User.first_name.ilike(pattern),
                    User.last_name.ilike(pattern),
                    User.username.ilike(pattern),
                ),
            )

        count_stmt = select(func.count()).select_from(User)
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        stmt = select(User)
        if filters:
            stmt = stmt.where(*filters)
        stmt = stmt.order_by(User.email.asc(), User.id.asc()).offset(offset).limit(limit)
        return list(self._db.scalars(stmt).all()), total