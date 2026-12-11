"""User persistence queries."""

import uuid

from sqlalchemy import func, or_, select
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

    def create(self, user: User) -> User:
        """Persist a new user."""
        self._db.add(user)
        self._db.commit()
        self._db.refresh(user)
        return user

    def save(self, user: User) -> User:
        """Persist user changes."""
        self._db.add(user)
        self._db.commit()
        self._db.refresh(user)
        return user

    def list_users(
        self,
        *,
        search: str | None,
        offset: int,
        limit: int,
    ) -> tuple[list[User], int]:
        """Return paginated users with optional email/name search."""
        filters: list = []
        if search:
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    User.email.ilike(term),
                    User.first_name.ilike(term),
                    User.last_name.ilike(term),
                )
            )

        count_stmt = select(func.count()).select_from(User)
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        stmt = select(User)
        if filters:
            stmt = stmt.where(*filters)
        stmt = stmt.order_by(User.email.asc(), User.id.asc()).offset(offset).limit(limit)
        rows = list(self._db.scalars(stmt).all())
        return rows, total