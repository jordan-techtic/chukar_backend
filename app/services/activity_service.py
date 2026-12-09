"""Activity business logic."""

import uuid
from datetime import date

from app.core.activity_types import ALLOWED_ACTIVITY_TYPES
from app.exceptions.domain import BadRequestError, ConflictError, NotFoundError
from app.models.activity import Activity
from app.repositories.activity_repository import ActivityRepository
from app.schemas.activity import (
    ActivityCreateRequest,
    ActivityListData,
    ActivityResponse,
    ActivityUpdateRequest,
    parse_end_date,
)
from app.schemas.activity_sort import ALLOWED_ACTIVITY_SORT_FIELDS
from app.schemas.pagination import PaginationParams, build_pagination_meta


class ActivityService:
    """Marketing calendar activity use cases."""

    def __init__(self, repository: ActivityRepository) -> None:
        self._repository = repository

    @staticmethod
    def _serialize(activity: Activity) -> ActivityResponse:
        """Map ORM activity to API response."""
        return ActivityResponse(
            id=str(activity.id),
            name=activity.name,
            date_range=activity.date_range,
            description=activity.description,
            activity_name=activity.activity_name,
            event_title=activity.event_title,
            event_subtitle=activity.event_subtitle,
            activity_type=activity.activity_type,
            end_date=activity.end_date.isoformat() if activity.end_date else None,
        )

    @staticmethod
    def _parse_end_date(raw: str) -> date:
        """Validate and parse end_date; raises BadRequestError on invalid format."""
        try:
            return parse_end_date(raw.strip())
        except ValueError as exc:
            raise BadRequestError(
                message="end_date must be a valid ISO 8601 date (YYYY-MM-DD).",
                code="INVALID_END_DATE",
            ) from exc

    def list_activities(
        self,
        *,
        search: str | None,
        pagination: PaginationParams,
        sort: str | None,
    ) -> ActivityListData:
        """Return paginated active activities."""
        if sort and sort not in ALLOWED_ACTIVITY_SORT_FIELDS:
            raise BadRequestError(
                message=f"sort must be one of: {', '.join(sorted(ALLOWED_ACTIVITY_SORT_FIELDS))}.",
                code="INVALID_SORT_FIELD",
            )
        sort_field = ActivityRepository.normalize_sort_field(sort)
        items, total = self._repository.list_activities(
            search=search,
            offset=pagination.offset,
            limit=pagination.limit,
            sort_field=sort_field,
            sort_desc=False,
        )
        serialized = [self._serialize(item) for item in items]
        meta = build_pagination_meta(total=total, page=pagination.page, limit=pagination.limit)
        return ActivityListData.from_page(serialized, meta)

    def create_activity(self, payload: ActivityCreateRequest) -> ActivityResponse:
        """
        Create a marketing activity (monthly calendar or popup modal).

        Raises:
            BadRequestError: Invalid popup activity_type or end_date.
            ConflictError: Duplicate name or popup uniqueness violation.
        """
        if payload.is_popup_create():
            return self._create_popup_activity(payload)
        return self._create_monthly_activity(payload)

    def _create_monthly_activity(self, payload: ActivityCreateRequest) -> ActivityResponse:
        """Create activity from monthly calendar fields."""
        assert payload.name is not None and payload.date_range is not None
        if self._repository.exists_by_name(payload.name):
            raise ConflictError(
                message="An activity with this name already exists.",
                code="ACTIVITY_NAME_ALREADY_EXISTS",
            )
        activity = Activity(
            name=payload.name,
            date_range=payload.date_range,
            description=payload.description,
            is_active=True,
        )
        created = self._repository.create(activity)
        return self._serialize(created)

    def _create_popup_activity(self, payload: ActivityCreateRequest) -> ActivityResponse:
        """Create activity from create-activity-popup fields."""
        assert payload.activity_name and payload.event_title and payload.end_date
        if payload.activity_type not in ALLOWED_ACTIVITY_TYPES:
            raise BadRequestError(
                message=(
                    "activity_type is invalid. Allowed values: "
                    + ", ".join(sorted(ALLOWED_ACTIVITY_TYPES))
                ),
                code="INVALID_ACTIVITY_TYPE",
            )
        end_date = self._parse_end_date(payload.end_date)
        if self._repository.exists_by_event_title(payload.event_title):
            raise ConflictError(
                message="An activity with this event title already exists.",
                code="EVENT_TITLE_ALREADY_EXISTS",
            )
        if self._repository.exists_by_name_and_end_date(payload.activity_name, end_date):
            raise ConflictError(
                message="An activity with this name already exists for the given end date.",
                code="ACTIVITY_NAME_ALREADY_EXISTS",
            )
        popup_name = payload.activity_name
        if self._repository.exists_by_name(popup_name):
            raise ConflictError(
                message="An activity with this name already exists.",
                code="ACTIVITY_NAME_ALREADY_EXISTS",
            )
        activity = Activity(
            name=popup_name,
            date_range=end_date.isoformat(),
            description=payload.description,
            activity_name=payload.activity_name,
            event_title=payload.event_title,
            event_subtitle=payload.event_subtitle,
            activity_type=payload.activity_type,
            end_date=end_date,
            is_active=True,
        )
        created = self._repository.create(activity)
        return self._serialize(created)

    def update_activity(self, activity_id: uuid.UUID, payload: ActivityUpdateRequest) -> ActivityResponse:
        """
        Update a monthly calendar activity.

        Raises:
            NotFoundError: Activity not found.
            ConflictError: Duplicate name.
        """
        activity = self._repository.get_active_by_id(activity_id)
        if activity is None:
            raise NotFoundError("Activity not found.")
        if self._repository.exists_by_name(payload.name, exclude_id=activity.id):
            raise ConflictError(
                message="An activity with this name already exists.",
                code="ACTIVITY_NAME_ALREADY_EXISTS",
            )
        activity.name = payload.name
        activity.date_range = payload.date_range
        activity.description = payload.description
        updated = self._repository.save(activity)
        return self._serialize(updated)

    def delete_activity(self, activity_id: uuid.UUID) -> None:
        """
        Delete an activity.

        Raises:
            NotFoundError: Activity not found.
        """
        activity = self._repository.get_active_by_id(activity_id)
        if activity is None:
            raise NotFoundError("Activity not found.")
        self._repository.delete(activity)