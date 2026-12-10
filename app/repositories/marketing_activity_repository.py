"""Marketing activity persistence."""

from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.marketing_activity import MarketingActivity

ALLOWED_SORT_COLUMNS = {
    "activity_name": MarketingActivity.activity_name,
    "activity_type": MarketingActivity.activity_type,
    "created_at": MarketingActivity.created_at,
}


class MarketingActivityRepository:
    """Database access for marketing activities."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, activity: MarketingActivity) -> MarketingActivity:
        self._db.add(activity)
        self._db.flush()
        self._db.refresh(activity)
        return activity

    def get_active_by_id(self, activity_id: uuid.UUID) -> MarketingActivity | None:
        stmt = select(MarketingActivity).where(
            MarketingActivity.id == activity_id,
            MarketingActivity.is_active.is_(True),
        )
        return self._db.scalars(stmt).first()

    def exists_active_by_name(self, name: str, *, exclude_id: uuid.UUID | None = None) -> bool:
        stmt = select(func.count()).select_from(MarketingActivity).where(
            MarketingActivity.is_active.is_(True),
            func.lower(MarketingActivity.activity_name) == name.strip().lower(),
        )
        if exclude_id is not None:
            stmt = stmt.where(MarketingActivity.id != exclude_id)
        return (self._db.scalar(stmt) or 0) > 0

    def exists_by_campaign_code(
        self,
        campaign_code: str,
        *,
        exclude_id: uuid.UUID | None = None,
    ) -> bool:
        code = campaign_code.strip()
        stmt = select(func.count()).select_from(MarketingActivity).where(
            MarketingActivity.is_active.is_(True),
            MarketingActivity.campaign_code.isnot(None),
            func.lower(MarketingActivity.campaign_code) == code.lower(),
        )
        if exclude_id is not None:
            stmt = stmt.where(MarketingActivity.id != exclude_id)
        return (self._db.scalar(stmt) or 0) > 0

    def list_paginated(
        self,
        *,
        search: str | None,
        sort: str,
        offset: int,
        limit: int,
    ) -> tuple[list[MarketingActivity], int]:
        filters = [MarketingActivity.is_active.is_(True)]
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    MarketingActivity.activity_name.ilike(pattern),
                    MarketingActivity.notes.ilike(pattern),
                    MarketingActivity.activity_type.ilike(pattern),
                    MarketingActivity.campaign_code.ilike(pattern),
                ),
            )

        count_stmt = select(func.count()).select_from(MarketingActivity).where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        descending = sort.startswith("-")
        sort_key = sort[1:] if descending else sort
        column = ALLOWED_SORT_COLUMNS[sort_key]
        order_clause = column.desc() if descending else column.asc()

        stmt = (
            select(MarketingActivity)
            .where(*filters)
            .order_by(order_clause, MarketingActivity.id.asc())
            .offset(offset)
            .limit(limit)
        )
        return list(self._db.scalars(stmt).all()), total

    def refresh(self, activity: MarketingActivity) -> MarketingActivity:
        self._db.flush()
        self._db.refresh(activity)
        return activity

    def soft_delete(self, activity: MarketingActivity) -> None:
        activity.is_active = False
        self._db.flush()