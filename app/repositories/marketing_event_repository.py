"""Marketing event persistence."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.marketing_event import MarketingEvent

ALLOWED_SORT_COLUMNS = {
    "start_date": MarketingEvent.start_date,
    "title": MarketingEvent.title,
    "created_at": MarketingEvent.created_at,
}


class MarketingEventRepository:
    """Database access for marketing events."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, event: MarketingEvent) -> MarketingEvent:
        """Persist a new event."""
        self._db.add(event)
        self._db.flush()
        self._db.refresh(event)
        return event

    def get_active_by_id(self, event_id: uuid.UUID) -> MarketingEvent | None:
        """Return an active event by id."""
        stmt = select(MarketingEvent).where(
            MarketingEvent.id == event_id,
            MarketingEvent.is_active.is_(True),
        )
        return self._db.scalars(stmt).first()

    def exists_duplicate_title_start(
        self,
        *,
        title: str,
        start_date: datetime,
        exclude_id: uuid.UUID | None = None,
    ) -> bool:
        """Check for another active event with the same title and start date."""
        stmt = select(func.count()).select_from(MarketingEvent).where(
            MarketingEvent.is_active.is_(True),
            func.lower(MarketingEvent.title) == title.strip().lower(),
            MarketingEvent.start_date == start_date,
        )
        if exclude_id is not None:
            stmt = stmt.where(MarketingEvent.id != exclude_id)
        return (self._db.scalar(stmt) or 0) > 0

    def list_paginated(
        self,
        *,
        search: str | None,
        sort: str,
        offset: int,
        limit: int,
    ) -> tuple[list[MarketingEvent], int]:
        """List active events with search, sort, and pagination."""
        filters = [MarketingEvent.is_active.is_(True)]
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    MarketingEvent.title.ilike(pattern),
                    MarketingEvent.description.ilike(pattern),
                    MarketingEvent.campaign_code.ilike(pattern),
                ),
            )

        count_stmt = select(func.count()).select_from(MarketingEvent).where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        descending = sort.startswith("-")
        sort_key = sort[1:] if descending else sort
        column = ALLOWED_SORT_COLUMNS[sort_key]
        order_clause = column.desc() if descending else column.asc()

        stmt = (
            select(MarketingEvent)
            .where(*filters)
            .order_by(order_clause, MarketingEvent.id.desc())
            .offset(offset)
            .limit(limit)
        )
        rows = list(self._db.scalars(stmt).all())
        return rows, total

    def refresh(self, event: MarketingEvent) -> MarketingEvent:
        """Flush and reload."""
        self._db.flush()
        self._db.refresh(event)
        return event

    def soft_delete(self, event: MarketingEvent) -> None:
        """Mark event inactive."""
        event.is_active = False
        self._db.flush()