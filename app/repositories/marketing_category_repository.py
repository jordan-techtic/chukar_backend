"""Marketing category persistence."""

from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.marketing_category import MarketingCategory


class MarketingCategoryRepository:
    """Database access for marketing categories."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, category: MarketingCategory) -> MarketingCategory:
        self._db.add(category)
        self._db.flush()
        self._db.refresh(category)
        return category

    def get_active_by_id(self, category_id: uuid.UUID) -> MarketingCategory | None:
        stmt = select(MarketingCategory).where(
            MarketingCategory.id == category_id,
            MarketingCategory.is_active.is_(True),
        )
        return self._db.scalars(stmt).first()

    def exists_by_name(self, name: str, *, exclude_id: uuid.UUID | None = None) -> bool:
        stmt = select(func.count()).select_from(MarketingCategory).where(
            MarketingCategory.is_active.is_(True),
            func.lower(MarketingCategory.category_name) == name.strip().lower(),
        )
        if exclude_id is not None:
            stmt = stmt.where(MarketingCategory.id != exclude_id)
        return (self._db.scalar(stmt) or 0) > 0

    def list_paginated(
        self,
        *,
        search: str | None,
        offset: int,
        limit: int,
    ) -> tuple[list[MarketingCategory], int]:
        filters = [MarketingCategory.is_active.is_(True)]
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    MarketingCategory.category_name.ilike(pattern),
                    MarketingCategory.description.ilike(pattern),
                ),
            )

        count_stmt = select(func.count()).select_from(MarketingCategory).where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        stmt = (
            select(MarketingCategory)
            .where(*filters)
            .order_by(MarketingCategory.category_name.asc(), MarketingCategory.id.asc())
            .offset(offset)
            .limit(limit)
        )
        return list(self._db.scalars(stmt).all()), total

    def refresh(self, category: MarketingCategory) -> MarketingCategory:
        self._db.flush()
        self._db.refresh(category)
        return category

    def soft_delete(self, category: MarketingCategory) -> None:
        category.is_active = False
        self._db.flush()