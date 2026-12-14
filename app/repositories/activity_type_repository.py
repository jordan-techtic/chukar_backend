"""Activity type persistence queries."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.activity_type import ActivityType


class ActivityTypeRepository:
    """Data access for marketing activity types."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_name(self, activity_name: str) -> ActivityType | None:
        """Load an active activity type by unique name."""
        stmt = select(ActivityType).where(
            ActivityType.activity_name == activity_name,
            ActivityType.is_active.is_(True),
        )
        return self._db.scalars(stmt).first()

    def get_by_id(self, activity_type_id: uuid.UUID) -> ActivityType | None:
        """Load an active activity type by primary key."""
        activity_type = self._db.get(ActivityType, activity_type_id)
        if activity_type is None or not activity_type.is_active:
            return None
        return activity_type

    def list_by_ids(self, activity_type_ids: list[uuid.UUID]) -> list[ActivityType]:
        """Return active activity types for the given ids (may be fewer than requested)."""
        if not activity_type_ids:
            return []
        stmt = select(ActivityType).where(
            ActivityType.id.in_(activity_type_ids),
            ActivityType.is_active.is_(True),
        )
        return list(self._db.scalars(stmt).all())

    def create(self, activity_type: ActivityType) -> ActivityType:
        """Persist a new activity type."""
        self._db.add(activity_type)
        self._db.commit()
        self._db.refresh(activity_type)
        return activity_type