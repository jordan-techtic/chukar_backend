"""Audit log persistence queries."""

import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog


class AuditLogRepository:
    """Data access for audit log entries."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, entry: AuditLog) -> AuditLog:
        """Persist a new audit log row."""
        self._db.add(entry)
        self._db.commit()
        self._db.refresh(entry)
        return entry

    def list_entries(
        self,
        *,
        range_start: datetime | None,
        range_end: datetime | None,
        offset: int,
        limit: int,
    ) -> tuple[list[AuditLog], int]:
        """Return paginated audit logs ordered by newest first."""
        filters: list = []
        if range_start is not None:
            filters.append(AuditLog.created_at >= range_start)
        if range_end is not None:
            filters.append(AuditLog.created_at <= range_end)

        count_stmt = select(func.count()).select_from(AuditLog)
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        stmt = select(AuditLog)
        if filters:
            stmt = stmt.where(*filters)
        stmt = stmt.order_by(AuditLog.created_at.desc(), AuditLog.id.asc()).offset(offset).limit(limit)
        rows = list(self._db.scalars(stmt).all())
        return rows, total