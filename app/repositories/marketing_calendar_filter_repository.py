"""Persistence for saved marketing calendar advance filters."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.marketing_calendar_filter import MarketingCalendarFilter


class MarketingCalendarFilterRepository:
    """Data access for user filter presets."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_user_and_fingerprint(
        self,
        user_id: uuid.UUID,
        fingerprint: str,
    ) -> MarketingCalendarFilter | None:
        """Return an active preset matching the user and fingerprint."""
        stmt = select(MarketingCalendarFilter).where(
            MarketingCalendarFilter.user_id == user_id,
            MarketingCalendarFilter.fingerprint == fingerprint,
            MarketingCalendarFilter.is_active.is_(True),
        )
        return self._db.scalars(stmt).first()

    def create(self, preset: MarketingCalendarFilter) -> MarketingCalendarFilter:
        """Persist a new filter preset."""
        self._db.add(preset)
        self._db.commit()
        self._db.refresh(preset)
        return preset