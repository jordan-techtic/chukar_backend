"""User and invite persistence queries."""

import uuid
from datetime import datetime

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.models.user import User, UserInvite


def normalize_email(email: str) -> str:
    """Canonical email form used for storage and lookups."""
    return email.strip().lower()


class UserRepository:
    """Data access for users. All email comparisons are case-insensitive."""

    def __init__(self, db: Session) -> None:
        self._db = db

    @property
    def session(self) -> Session:
        """Underlying session (for services coordinating multi-row writes)."""
        return self._db

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        """Load a user by primary key."""
        return self._db.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        """Load a user by email address (case-insensitive)."""
        stmt = select(User).where(func.lower(User.email) == normalize_email(email))
        return self._db.scalars(stmt).first()

    def email_taken_by_other(self, user_id: uuid.UUID, email: str) -> bool:
        """Return True when another user already uses the email (case-insensitive)."""
        stmt = select(User.id).where(
            func.lower(User.email) == normalize_email(email),
            User.id != user_id,
        )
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

    def delete(self, user: User) -> None:
        """Delete a user row and its invite tokens (explicit; SQLite does not enforce FKs)."""
        self._db.execute(delete(UserInvite).where(UserInvite.user_id == user.id))
        self._db.delete(user)
        self._db.commit()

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


class UserInviteRepository:
    """Data access for single-use invite tokens (stored hashed)."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def add(self, invite: UserInvite) -> UserInvite:
        """Stage an invite in the current transaction (caller commits)."""
        self._db.add(invite)
        return invite

    def get_by_token_hash(self, token_hash: str) -> UserInvite | None:
        """Look up an invite by token hash."""
        stmt = select(UserInvite).where(UserInvite.token_hash == token_hash)
        return self._db.scalars(stmt).first()

    def mark_used(self, invite_id: uuid.UUID, *, now: datetime) -> bool:
        """Conditionally consume an invite; False if it was used/revoked concurrently.

        Flushes but does not commit (caller commits together with the activation).
        """
        result = self._db.execute(
            update(UserInvite)
            .where(
                UserInvite.id == invite_id,
                UserInvite.used_at.is_(None),
                UserInvite.revoked_at.is_(None),
            )
            .values(used_at=now)
            .execution_options(synchronize_session="fetch")
        )
        return result.rowcount == 1

    def revoke_pending_for_user(self, user_id: uuid.UUID, *, now: datetime) -> None:
        """Revoke every unused, unrevoked invite of a user (caller commits)."""
        self._db.execute(
            update(UserInvite)
            .where(
                UserInvite.user_id == user_id,
                UserInvite.used_at.is_(None),
                UserInvite.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
