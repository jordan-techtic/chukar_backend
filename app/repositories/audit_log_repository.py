"""Audit log persistence queries."""

import uuid
from collections.abc import Iterable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.user import User
from app.utils.date_bounds import DateTimeBounds


class AuditLogRepository:
    """Data access for audit log entries."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, entry: AuditLog) -> AuditLog:
        """Persist and commit a new audit log row."""
        self._db.add(entry)
        self._db.commit()
        self._db.refresh(entry)
        return entry

    def add(self, entry: AuditLog) -> AuditLog:
        """Add + flush an audit row inside the current transaction (no commit)."""
        self._db.add(entry)
        self._db.flush()
        return entry

    def rollback(self) -> None:
        """Roll back the current transaction (used before recording a FAILED row)."""
        self._db.rollback()

    def get_users_by_ids(self, user_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, User]:
        """Load the users referenced by a page of logs in one IN query."""
        ids = set(user_ids)
        if not ids:
            return {}
        return {user.id: user for user in self._db.scalars(select(User).where(User.id.in_(ids)))}

    def list_entries(
        self,
        *,
        bounds: DateTimeBounds,
        offset: int,
        limit: int,
    ) -> tuple[list[AuditLog], int]:
        """Return paginated audit logs ordered by newest first."""
        filters: list = []
        if bounds.start is not None:
            filters.append(AuditLog.created_at >= bounds.start)
        if bounds.end is not None:
            filters.append(bounds.end_condition(AuditLog.created_at))

        count_stmt = select(func.count()).select_from(AuditLog)
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        stmt = select(AuditLog)
        if filters:
            stmt = stmt.where(*filters)
        stmt = (
            stmt.order_by(AuditLog.created_at.desc(), AuditLog.id.asc())
            .offset(offset)
            .limit(limit)
        )
        rows = list(self._db.scalars(stmt).all())
        return rows, total
