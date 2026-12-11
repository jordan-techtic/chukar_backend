"""Activity type persistence queries."""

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

    def create(self, activity_type: ActivityType) -> ActivityType:
        """Persist a new activity type."""
        self._db.add(activity_type)
        self._db.commit()
        self._db.refresh(activity_type)
        return activity_type