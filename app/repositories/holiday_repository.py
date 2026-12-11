"""Holiday persistence queries."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.holiday import Holiday


class HolidayRepository:
    """Data access for holidays."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, holiday_id: uuid.UUID) -> Holiday | None:
        """Load a holiday by id when active."""
        holiday = self._db.get(Holiday, holiday_id)
        if holiday is None or not holiday.is_active:
            return None
        return holiday

    def get_by_name(
        self,
        holiday_name: str,
        *,
        exclude_id: uuid.UUID | None = None,
    ) -> Holiday | None:
        """Load an active holiday by unique name."""
        stmt = select(Holiday).where(
            Holiday.holiday_name == holiday_name,
            Holiday.is_active.is_(True),
        )
        if exclude_id is not None:
            stmt = stmt.where(Holiday.id != exclude_id)
        return self._db.scalars(stmt).first()

    def create(self, holiday: Holiday) -> Holiday:
        """Persist a new holiday."""
        self._db.add(holiday)
        self._db.commit()
        self._db.refresh(holiday)
        return holiday

    def save(self, holiday: Holiday) -> Holiday:
        """Commit changes to an existing holiday."""
        self._db.add(holiday)
        self._db.commit()
        self._db.refresh(holiday)
        return holiday

    def list_active(
        self,
        *,
        search: str | None,
        offset: int,
        limit: int,
    ) -> tuple[list[Holiday], int]:
        """Return paginated active holidays and total count."""
        filters = [Holiday.is_active.is_(True)]
        if search:
            term = f"%{search.strip()}%"
            filters.append(Holiday.holiday_name.ilike(term))

        count_stmt = select(func.count()).select_from(Holiday).where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        stmt = (
            select(Holiday)
            .where(*filters)
            .order_by(Holiday.start_date.desc(), Holiday.id.asc())
            .offset(offset)
            .limit(limit)
        )
        rows = list(self._db.scalars(stmt).all())
        return rows, total