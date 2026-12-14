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
    def get_for_user(
        self,
        filter_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> MarketingCalendarFilter | None:
        """Return the user's active preset by id (None if missing or owned by someone else)."""
        stmt = select(MarketingCalendarFilter).where(
            MarketingCalendarFilter.id == filter_id,
            MarketingCalendarFilter.user_id == user_id,
            MarketingCalendarFilter.is_active.is_(True),
        )
        return self._db.scalars(stmt).first()

    def list_for_user(self, user_id: uuid.UUID) -> list[MarketingCalendarFilter]:
        """Return the user's active presets, newest first."""
        stmt = (
            select(MarketingCalendarFilter)
            .where(
                MarketingCalendarFilter.user_id == user_id,
                MarketingCalendarFilter.is_active.is_(True),
            )
            .order_by(MarketingCalendarFilter.created_at.desc(), MarketingCalendarFilter.id.asc())
        )
        return list(self._db.scalars(stmt).all())

    def delete(self, preset: MarketingCalendarFilter) -> None:
        """
        Hard-delete a preset (commits).

        Hard delete keeps the (user_id, fingerprint) unique constraint free so the same
        combination can be saved again later.
        """
        self._db.delete(preset)
        self._db.commit()
