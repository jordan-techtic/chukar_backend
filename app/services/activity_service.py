"""Marketing activity business logic."""

import uuid

from app.exceptions.domain import BadRequestError, ConflictError, NotFoundError
from app.models.activity import Activity
from app.repositories.activity_repository import ActivityRepository
from app.schemas.activity import (
    ALLOWED_ACTIVITY_TYPES,
    ActivityCreateRequest,
    ActivityListQuery,
    ActivityUpdateRequest,
)
from app.utils.date_range import derive_sort_end_date, validate_date_range_format
from app.utils.datetime_parse import parse_iso_date


class ActivityService:
    """Use cases for marketing activities."""

    def __init__(self, activity_repository: ActivityRepository) -> None:
        self._activities = activity_repository

    def create_activity(
        self,
        payload: ActivityCreateRequest,
        *,
        created_by_id: uuid.UUID | None,
    ) -> Activity:
        """Create an activity after validation and uniqueness checks."""
        if payload.is_calendar_contract():
            return self._create_calendar_activity(payload, created_by_id=created_by_id)
        return self._create_popup_activity(payload, created_by_id=created_by_id)

    def _create_calendar_activity(
        self,
        payload: ActivityCreateRequest,
        *,
        created_by_id: uuid.UUID | None,
    ) -> Activity:
        """Create via monthly-calendar name/date_range contract."""
        assert payload.activity_name is not None
        assert payload.date_range is not None
        if self._activities.get_by_name(payload.activity_name):
            raise ConflictError(
                "An activity with this name already exists.",
                code="ACTIVITY_NAME_EXISTS",
            )

        end = derive_sort_end_date(payload.date_range)
        activity = Activity(
            activity_name=payload.activity_name,
            date_range=payload.date_range,
            event_title=payload.event_title or payload.activity_name,
            event_subtitle=payload.event_subtitle or "",
            activity_type=payload.activity_type or "Event",
            description=payload.description or "",
            end_date=end,
            created_by_id=created_by_id,
            is_active=True,
        )
        return self._activities.create(activity)

    def _create_popup_activity(
        self,
        payload: ActivityCreateRequest,
        *,
        created_by_id: uuid.UUID | None,
    ) -> Activity:
        """Create via create-activity-popup contract."""
        assert payload.activity_name is not None
        assert payload.activity_type is not None
        assert payload.description is not None
        assert payload.end_date is not None

        normalized_type = payload.activity_type.strip()
        if normalized_type not in ALLOWED_ACTIVITY_TYPES:
            raise BadRequestError(
                "Invalid activity type. Choose a supported type such as Blog or Event.",
                code="INVALID_ACTIVITY_TYPE",
                fields={"activity_type": "Must be one of the allowed activity types."},
            )

        try:
            end = parse_iso_date(payload.end_date.strip())
        except ValueError as exc:
            raise BadRequestError(
                "Invalid end date format. Use ISO 8601 YYYY-MM-DD.",
                code="INVALID_END_DATE",
                fields={"end_date": "Invalid date format."},
            ) from exc

        event_title = payload.event_title or payload.activity_name
        if self._activities.find_conflict(
            activity_name=payload.activity_name,
            event_title=event_title,
            end_date=end,
        ):
            raise ConflictError(
                "An activity with this title or name already exists for the selected end date.",
                code="ACTIVITY_ALREADY_EXISTS",
            )

        activity = Activity(
            activity_name=payload.activity_name,
            date_range=end.isoformat(),
            event_title=event_title,
            event_subtitle=payload.event_subtitle or "",
            activity_type=normalized_type,
            description=payload.description,
            end_date=end,
            created_by_id=created_by_id,
            is_active=True,
        )
        return self._activities.create(activity)

    def list_activities(self, query: ActivityListQuery) -> tuple[list[Activity], int]:
        """List activities with search, sort, and pagination."""
        sort_desc = query.sort in {"end_date", "created_at"}
        return self._activities.list_active(
            search=query.search,
            offset=query.offset,
            limit=query.limit,
            sort_field=query.sort,
            sort_desc=sort_desc,
        )

    def update_activity(self, activity_id: uuid.UUID, payload: ActivityUpdateRequest) -> Activity:
        """Update an activity for the monthly calendar profile menu."""
        activity = self._activities.get_by_id(activity_id)
        if activity is None:
            raise NotFoundError("Activity not found.", code="ACTIVITY_NOT_FOUND")

        if payload.name != activity.activity_name:
            if self._activities.get_by_name(payload.name, exclude_id=activity_id):
                raise ConflictError(
                    "An activity with this name already exists.",
                    code="ACTIVITY_NAME_EXISTS",
                )

        try:
            validate_date_range_format(payload.date_range)
            end = derive_sort_end_date(payload.date_range)
        except ValueError as exc:
            raise BadRequestError(
                str(exc),
                code="INVALID_DATE_RANGE",
                fields={"date_range": "Invalid date range format."},
            ) from exc

        activity.activity_name = payload.name
        activity.event_title = payload.name
        activity.date_range = payload.date_range
        activity.end_date = end
        if payload.description is not None:
            activity.description = payload.description

        return self._activities.save(activity)

    def delete_activity(self, activity_id: uuid.UUID) -> None:
        """Soft-delete an activity."""
        activity = self._activities.get_by_id(activity_id)
        if activity is None:
            raise NotFoundError("Activity not found.", code="ACTIVITY_NOT_FOUND")
        self._activities.soft_delete(activity)