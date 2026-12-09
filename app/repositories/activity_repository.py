"""Activity persistence layer."""

import uuid
from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.schemas.activity_sort import DEFAULT_ACTIVITY_SORT_FIELD


class ActivityRepository:
    """Database access for marketing activities."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, activity: Activity) -> Activity:
        """Persist a new activity."""
        self._db.add(activity)
        self._db.commit()
        self._db.refresh(activity)
        return activity

    def get_active_by_id(self, activity_id: uuid.UUID) -> Activity | None:
        """Return an active activity by id."""
        activity = self._db.get(Activity, activity_id)
        if activity is None or not activity.is_active:
            return None
        return activity

    def delete(self, activity: Activity) -> None:
        """Hard-delete an activity."""
        self._db.delete(activity)
        self._db.commit()

    def exists_by_name(self, name: str, *, exclude_id: uuid.UUID | None = None) -> bool:
        """Return True when an active activity uses the name."""
        statement = select(Activity.id).where(Activity.name == name, Activity.is_active.is_(True))
        if exclude_id is not None:
            statement = statement.where(Activity.id != exclude_id)
        return self._db.scalar(statement) is not None

    def exists_by_event_title(self, event_title: str) -> bool:
        """Return True when an activity with the event title already exists."""
        statement = select(Activity.id).where(
            Activity.event_title == event_title,
            Activity.is_active.is_(True),
        )
        return self._db.scalar(statement) is not None

    def exists_by_name_and_end_date(self, activity_name: str, end_date: date) -> bool:
        """Return True when the same activity name exists for the given end date."""
        statement = select(Activity.id).where(
            Activity.activity_name == activity_name,
            Activity.end_date == end_date,
            Activity.is_active.is_(True),
        )
        return self._db.scalar(statement) is not None

    def list_activities(
        self,
        *,
        search: str | None,
        offset: int,
        limit: int,
        sort_field: str,
        sort_desc: bool,
    ) -> tuple[list[Activity], int]:
        """List active activities with search and pagination."""
        filters = [Activity.is_active.is_(True)]
        if search:
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    Activity.name.ilike(term),
                    Activity.date_range.ilike(term),
                    Activity.description.ilike(term),
                )
            )

        count_stmt = select(func.count()).select_from(Activity).where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        sort_column = {
            "name": Activity.name,
            "date_range": Activity.date_range,
            "created_at": Activity.created_at,
        }.get(sort_field, Activity.created_at)

        order = sort_column.desc() if sort_desc else sort_column.asc()
        statement = (
            select(Activity)
            .where(*filters)
            .order_by(order, Activity.id.asc())
            .offset(offset)
            .limit(limit)
        )
        return list(self._db.scalars(statement).all()), total

    def save(self, activity: Activity) -> Activity:
        """Commit updates to an existing activity."""
        self._db.commit()
        self._db.refresh(activity)
        return activity

    @staticmethod
    def normalize_sort_field(sort: str | None) -> str:
        """Return allow-listed sort field or default."""
        from app.schemas.activity_sort import ALLOWED_ACTIVITY_SORT_FIELDS

        if sort and sort in ALLOWED_ACTIVITY_SORT_FIELDS:
            return sort
        return DEFAULT_ACTIVITY_SORT_FIELD