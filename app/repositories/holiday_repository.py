"""Holiday persistence layer."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.holiday import Holiday


class HolidayRepository:
    """Database access for holidays."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, holiday: Holiday) -> Holiday:
        """Persist a new holiday."""
        self._db.add(holiday)
        self._db.commit()
        self._db.refresh(holiday)
        return holiday

    def get_by_id(self, holiday_id: uuid.UUID) -> Holiday | None:
        """Return a holiday by id."""
        return self._db.get(Holiday, holiday_id)

    def exists_by_name(self, holiday_name: str) -> bool:
        """Return True if the holiday name already exists."""
        statement = select(Holiday.id).where(Holiday.holiday_name == holiday_name)
        return self._db.scalar(statement) is not None

    def list_holidays(
        self,
        *,
        search: str | None,
        offset: int,
        limit: int,
    ) -> tuple[list[Holiday], int]:
        """
        List holidays with optional name search and pagination.

        Returns:
            Tuple of (page items, total matching count).
        """
        filters = []
        if search:
            filters.append(Holiday.holiday_name.ilike(f"%{search.strip()}%"))

        count_stmt = select(func.count()).select_from(Holiday)
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        statement = select(Holiday)
        if filters:
            statement = statement.where(*filters)
        statement = (
            statement.order_by(Holiday.start_date.asc(), Holiday.holiday_name.asc(), Holiday.id.asc())
            .offset(offset)
            .limit(limit)
        )
        items = list(self._db.scalars(statement).all())
        return items, total