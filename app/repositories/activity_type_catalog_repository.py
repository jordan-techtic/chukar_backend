"""Activity type catalog persistence."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.activity_type_catalog import ActivityTypeCatalog


class ActivityTypeCatalogRepository:
    """Database access for configurable activity types."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, entity: ActivityTypeCatalog) -> ActivityTypeCatalog:
        """Persist a new activity type catalog row."""
        self._db.add(entity)
        self._db.flush()
        self._db.refresh(entity)
        return entity

    def exists_active_by_name(self, activity_name: str, *, exclude_id: uuid.UUID | None = None) -> bool:
        """Return True when an active row already uses the given activity name."""
        stmt = select(func.count()).select_from(ActivityTypeCatalog).where(
            ActivityTypeCatalog.is_active.is_(True),
            func.lower(ActivityTypeCatalog.activity_name) == activity_name.lower(),
        )
        if exclude_id is not None:
            stmt = stmt.where(ActivityTypeCatalog.id != exclude_id)
        count = self._db.scalar(stmt) or 0
        return count > 0