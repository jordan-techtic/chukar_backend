"""Activity persistence queries."""

import uuid
from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.activity_type import ActivityType


class ActivityRepository:
    """Data access for marketing activities."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def find_conflict(
        self,
        *,
        activity_name: str,
        event_title: str,
        end_date: date,
        exclude_id: uuid.UUID | None = None,
    ) -> Activity | None:
        """
        Return an active activity colliding on a DB-unique key.

        Keys: ``(activity_name, end_date)`` and ``(event_title, end_date)``.
        """
        stmt = select(Activity).where(
            Activity.is_active.is_(True),
            Activity.end_date == end_date,
            or_(
                Activity.event_title == event_title,
                Activity.activity_name == activity_name,
            ),
        )
        if exclude_id is not None:
            stmt = stmt.where(Activity.id != exclude_id)
        return self._db.scalars(stmt).first()

    def get_by_event_title(
        self,
        event_title: str,
        *,
        exclude_id: uuid.UUID | None = None,
    ) -> Activity | None:
        """Load an active activity by event title (any date)."""
        stmt = select(Activity).where(
            Activity.event_title == event_title,
            Activity.is_active.is_(True),
        )
        if exclude_id is not None:
            stmt = stmt.where(Activity.id != exclude_id)
        return self._db.scalars(stmt).first()

    def campaign_code_in_use(self, campaign_code: str) -> bool:
        """True when any row (active or soft-deleted) already holds ``campaign_code``."""
        stmt = select(Activity.id).where(Activity.campaign_code == campaign_code).limit(1)
        return self._db.scalars(stmt).first() is not None

    def list_active_activity_type_names(self) -> list[str]:
        """Return names of active rows in the configurable ``activity_types`` table."""
        stmt = select(ActivityType.activity_name).where(ActivityType.is_active.is_(True))
        return list(self._db.scalars(stmt).all())

    def get_by_name(
        self,
        activity_name: str,
        *,
        exclude_id: uuid.UUID | None = None,
    ) -> Activity | None:
        """Load an active activity by unique display name."""
        stmt = select(Activity).where(
            Activity.activity_name == activity_name,
            Activity.is_active.is_(True),
        )
        if exclude_id is not None:
            stmt = stmt.where(Activity.id != exclude_id)
        return self._db.scalars(stmt).first()

    def get_by_campaign_code(
        self,
        campaign_code: str,
        *,
        exclude_id: uuid.UUID | None = None,
    ) -> Activity | None:
        """Load an active activity by unique campaign code."""
        stmt = select(Activity).where(
            Activity.campaign_code == campaign_code,
            Activity.is_active.is_(True),
        )
        if exclude_id is not None:
            stmt = stmt.where(Activity.id != exclude_id)
        return self._db.scalars(stmt).first()

    def get_by_title_on_date(
        self,
        title: str,
        on_date: date,
        *,
        exclude_id: uuid.UUID | None = None,
    ) -> Activity | None:
        """Return an active activity with the same event title on the same calendar day."""
        stmt = select(Activity).where(
            Activity.is_active.is_(True),
            Activity.event_title == title,
            Activity.end_date == on_date,
        )
        if exclude_id is not None:
            stmt = stmt.where(Activity.id != exclude_id)
        return self._db.scalars(stmt).first()

    def create(self, activity: Activity) -> Activity:
        """
        Persist a new activity.

        Raises:
            IntegrityError: On a DB unique violation (the session is rolled back first).
        """
        return self._commit(activity)

    def save(self, activity: Activity) -> Activity:
        """
        Commit changes to an existing activity.

        Raises:
            IntegrityError: On a DB unique violation (the session is rolled back first).
        """
        return self._commit(activity)

    def _commit(self, activity: Activity) -> Activity:
        self._db.add(activity)
        try:
            self._db.commit()
        except IntegrityError:
            self._db.rollback()
            raise
        self._db.refresh(activity)
        return activity

    def get_by_id(self, activity_id: uuid.UUID) -> Activity | None:
        """Load one activity by id."""
        stmt = select(Activity).where(Activity.id == activity_id, Activity.is_active.is_(True))
        return self._db.scalars(stmt).first()

    def soft_delete(self, activity: Activity) -> None:
        """Mark an activity inactive."""
        activity.is_active = False
        self._db.add(activity)
        self._db.commit()

    def list_active(
        self,
        *,
        search: str | None,
        offset: int,
        limit: int,
        sort_field: str,
        sort_desc: bool,
    ) -> tuple[list[Activity], int]:
        """Return paginated active activities with optional search."""
        filters = [Activity.is_active.is_(True)]
        if search:
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    Activity.activity_name.ilike(term),
                    Activity.event_title.ilike(term),
                    Activity.date_range.ilike(term),
                    Activity.description.ilike(term),
                    Activity.campaign_code.ilike(term),
                )
            )

        count_stmt = select(func.count()).select_from(Activity).where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        order_column = self._sort_column(sort_field)
        ordering = order_column.desc() if sort_desc else order_column.asc()
        tie_breaker = Activity.id.asc()

        stmt = (
            select(Activity)
            .where(*filters)
            .order_by(ordering, tie_breaker)
            .offset(offset)
            .limit(limit)
        )
        rows = list(self._db.scalars(stmt).all())
        return rows, total

    def list_historical(
        self,
        *,
        range_start: date | None,
        range_end: date | None,
        offset: int,
        limit: int,
    ) -> tuple[list[Activity], int]:
        """Return paginated active activities filtered by calendar date (end_date)."""
        filters = [Activity.is_active.is_(True)]
        if range_start is not None:
            filters.append(Activity.end_date >= range_start)
        if range_end is not None:
            filters.append(Activity.end_date <= range_end)

        count_stmt = select(func.count()).select_from(Activity).where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        stmt = (
            select(Activity)
            .where(*filters)
            .order_by(Activity.end_date.desc(), Activity.id.asc())
            .offset(offset)
            .limit(limit)
        )
        rows = list(self._db.scalars(stmt).all())
        return rows, total

    def list_by_activity_type_names(
        self,
        *,
        activity_type_names: frozenset[str],
        offset: int,
        limit: int,
    ) -> tuple[list[Activity], int]:
        """Return paginated active activities matching any of the given type names."""
        if not activity_type_names:
            return [], 0

        filters = [
            Activity.is_active.is_(True),
            Activity.activity_type.in_(activity_type_names),
        ]

        count_stmt = select(func.count()).select_from(Activity).where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        stmt = (
            select(Activity)
            .where(*filters)
            .order_by(Activity.end_date.desc(), Activity.id.asc())
            .offset(offset)
            .limit(limit)
        )
        rows = list(self._db.scalars(stmt).all())
        return rows, total

    @staticmethod
    def _sort_column(sort_field: str):
        """Map allow-listed sort keys to ORM columns."""
        mapping = {
            "name": Activity.activity_name,
            "date_range": Activity.date_range,
            "end_date": Activity.end_date,
            "created_at": Activity.created_at,
        }
        return mapping[sort_field]