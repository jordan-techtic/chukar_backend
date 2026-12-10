"""Company holiday persistence."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.company_holiday import CompanyHoliday


class CompanyHolidayRepository:
    """Database access for company holidays."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, holiday: CompanyHoliday) -> CompanyHoliday:
        self._db.add(holiday)
        self._db.flush()
        self._db.refresh(holiday)
        return holiday

    def get_active_by_id(self, holiday_id: uuid.UUID) -> CompanyHoliday | None:
        stmt = select(CompanyHoliday).where(
            CompanyHoliday.id == holiday_id,
            CompanyHoliday.is_active.is_(True),
        )
        return self._db.scalars(stmt).first()

    def exists_by_name(self, name: str, *, exclude_id: uuid.UUID | None = None) -> bool:
        stmt = select(func.count()).select_from(CompanyHoliday).where(
            CompanyHoliday.is_active.is_(True),
            func.lower(CompanyHoliday.holiday_name) == name.strip().lower(),
        )
        if exclude_id is not None:
            stmt = stmt.where(CompanyHoliday.id != exclude_id)
        return (self._db.scalar(stmt) or 0) > 0

    def list_paginated(
        self,
        *,
        search: str | None,
        offset: int,
        limit: int,
    ) -> tuple[list[CompanyHoliday], int]:
        filters = [CompanyHoliday.is_active.is_(True)]
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(CompanyHoliday.holiday_name.ilike(pattern))

        count_stmt = select(func.count()).select_from(CompanyHoliday).where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        stmt = (
            select(CompanyHoliday)
            .where(*filters)
            .order_by(CompanyHoliday.start_date.asc(), CompanyHoliday.holiday_name.asc(), CompanyHoliday.id.asc())
            .offset(offset)
            .limit(limit)
        )
        return list(self._db.scalars(stmt).all()), total

    def refresh(self, holiday: CompanyHoliday) -> CompanyHoliday:
        self._db.flush()
        self._db.refresh(holiday)
        return holiday