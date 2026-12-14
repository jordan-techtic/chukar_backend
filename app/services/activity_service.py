"""Marketing activity business logic."""

import uuid

from app.exceptions.domain import BadRequestError, ConflictError, NotFoundError
from app.models.activity import Activity
from app.repositories.activity_repository import ActivityRepository
from app.schemas.activity import (
    ALLOWED_ACTIVITY_TYPES,
    MANAGE_ACTIVITY_TYPES,
    ActivityCreateRequest,
    ActivityListQuery,
    ActivityUpdateRequest,
)
from app.services.activity_notification_service import ActivityNotificationService
from app.services.audit_log_service import AuditLogService
from app.utils.campaign_code import generate_campaign_code
from app.utils.date_range import derive_sort_end_date, validate_date_range_format
from app.utils.datetime_parse import parse_iso_date, parse_iso_datetime


class ActivityService:
    """Use cases for marketing activities."""

    def __init__(
        self,
        activity_repository: ActivityRepository,
        notification_service: ActivityNotificationService | None = None,
        audit_log_service: AuditLogService | None = None,
    ) -> None:
        self._activities = activity_repository
        self._notifications = notification_service or ActivityNotificationService()
        self._audit_logs = audit_log_service

    def create_activity(
        self,
        payload: ActivityCreateRequest,
        *,
        created_by_id: uuid.UUID | None,
    ) -> Activity:
        """Create an activity after validation and uniqueness checks."""
        if payload.is_calendar_contract():
            activity = self._create_calendar_activity(payload, created_by_id=created_by_id)
        elif payload.is_annual_date_contract():
            activity = self._create_annual_date_activity(payload, created_by_id=created_by_id)
        elif payload.is_campaign_contract():
            activity = self._create_campaign_activity(payload, created_by_id=created_by_id)
        elif payload.is_manage_activity_contract():
            activity = self._create_manage_activity(payload, created_by_id=created_by_id)
        else:
            activity = self._create_popup_activity(payload, created_by_id=created_by_id)

        self._record_activity_audit(
            user_id=created_by_id,
            action=f"Created activity {activity.activity_name}",
            action_type="Create",
        )
        return activity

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

    def _create_annual_date_activity(
        self,
        payload: ActivityCreateRequest,
        *,
        created_by_id: uuid.UUID | None,
    ) -> Activity:
        """Create via annual-calendar title/date contract."""
        assert payload.title is not None
        assert payload.date is not None
        try:
            scheduled = parse_iso_datetime(payload.date.strip()).date()
        except ValueError as exc:
            raise BadRequestError(
                "Invalid date format. Use ISO 8601 datetime.",
                code="INVALID_DATE",
                fields={"date": "Invalid datetime format."},
            ) from exc

        event_title = payload.event_title or payload.title[:100]
        if self._activities.get_by_title_on_date(event_title, scheduled):
            raise ConflictError(
                "An activity with this title already exists.",
                code="ACTIVITY_NAME_EXISTS",
            )

        code = payload.campaign_code
        if code and self._activities.get_by_campaign_code(code):
            raise ConflictError(
                "An activity with this campaign code already exists.",
                code="ACTIVITY_CAMPAIGN_CODE_EXISTS",
            )
        if not code:
            code = generate_campaign_code(
                activity_date=scheduled,
                activity_type=payload.activity_type or "Event",
            )
            suffix = 1
            base_code = code
            while self._activities.get_by_campaign_code(code):
                code = f"{base_code}-{suffix}"
                suffix += 1

        activity = Activity(
            activity_name=payload.activity_name or payload.title[:120],
            date_range=scheduled.isoformat(),
            event_title=event_title,
            event_subtitle=payload.event_subtitle or "",
            activity_type=payload.activity_type or "Event",
            description=payload.description or "",
            end_date=scheduled,
            scheduled_date=scheduled,
            campaign_code=code,
            created_by_id=created_by_id,
            is_active=True,
        )
        return self._activities.create(activity)

    def _create_campaign_activity(
        self,
        payload: ActivityCreateRequest,
        *,
        created_by_id: uuid.UUID | None,
    ) -> Activity:
        """Create a campaign-scoped marketing activity."""
        assert payload.campaign_code is not None
        assert payload.title is not None
        if self._activities.get_by_campaign_code(payload.campaign_code):
            raise ConflictError(
                "An activity with this campaign code already exists.",
                code="ACTIVITY_CAMPAIGN_CODE_EXISTS",
            )

        from datetime import date as date_cls

        scheduled = date_cls.today()
        event_title = payload.event_title or payload.title[:100]
        activity = Activity(
            activity_name=payload.activity_name or payload.title[:120],
            date_range=scheduled.isoformat(),
            event_title=event_title,
            event_subtitle=payload.event_subtitle or "",
            activity_type=payload.activity_type or "Event",
            description=payload.description or "",
            end_date=scheduled,
            scheduled_date=scheduled,
            campaign_code=payload.campaign_code,
            created_by_id=created_by_id,
            is_active=True,
        )
        return self._activities.create(activity)

    def _create_manage_activity(
        self,
        payload: ActivityCreateRequest,
        *,
        created_by_id: uuid.UUID | None,
    ) -> Activity:
        """Create via manage-activity screen contract."""
        assert payload.activity_name is not None
        assert payload.activity_type is not None

        normalized_type = payload.activity_type.strip()
        if normalized_type not in MANAGE_ACTIVITY_TYPES:
            raise BadRequestError(
                "Invalid activity type. Choose Blog post, Email send, SMS send, or Social post.",
                code="INVALID_ACTIVITY_TYPE",
                fields={
                    "activity_type": (
                        "Must be one of: Blog post, Email send, SMS send, Social post."
                    ),
                },
            )

        if self._activities.get_by_name(payload.activity_name):
            raise ConflictError(
                "An activity with this name already exists.",
                code="ACTIVITY_NAME_EXISTS",
            )

        from datetime import date as date_cls

        scheduled = date_cls.today()
        notes = payload.notes if payload.notes is not None else ""
        activity = Activity(
            activity_name=payload.activity_name,
            date_range=scheduled.isoformat(),
            event_title=payload.activity_name[:100],
            event_subtitle=payload.event_subtitle or "",
            activity_type=normalized_type,
            description=notes,
            end_date=scheduled,
            scheduled_date=scheduled,
            created_by_id=created_by_id,
            is_active=True,
        )
        created = self._activities.create(activity)
        self._notifications.notify_activity_created(created)
        return created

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

    def get_activity(self, activity_id: uuid.UUID) -> Activity:
        """Return one active activity or raise not found."""
        activity = self._activities.get_by_id(activity_id)
        if activity is None:
            raise NotFoundError("Activity not found.", code="ACTIVITY_NOT_FOUND")
        return activity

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

    def update_activity(
        self,
        activity_id: uuid.UUID,
        payload: ActivityUpdateRequest,
        *,
        actor_user_id: uuid.UUID | None = None,
    ) -> Activity:
        """Update an activity (manage-activity or monthly calendar contract)."""
        if payload.is_manage_update():
            activity = self._update_manage_activity(activity_id, payload)
        else:
            activity = self._update_calendar_activity(activity_id, payload)
        self._record_activity_audit(
            user_id=actor_user_id,
            action=f"Updated activity {activity.activity_name}",
            action_type="Update",
        )
        return activity

    def _update_calendar_activity(
        self,
        activity_id: uuid.UUID,
        payload: ActivityUpdateRequest,
    ) -> Activity:
        """Update an activity for the monthly calendar profile menu."""
        activity = self._activities.get_by_id(activity_id)
        if activity is None:
            raise NotFoundError("Activity not found.", code="ACTIVITY_NOT_FOUND")

        assert payload.name is not None
        assert payload.date_range is not None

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

    def _update_manage_activity(
        self,
        activity_id: uuid.UUID,
        payload: ActivityUpdateRequest,
    ) -> Activity:
        """Update manage-activity screen row."""
        activity = self._activities.get_by_id(activity_id)
        if activity is None:
            raise NotFoundError("Activity not found.", code="ACTIVITY_NOT_FOUND")

        assert payload.activity_name is not None
        assert payload.activity_type is not None

        normalized_type = payload.activity_type.strip()
        if normalized_type not in MANAGE_ACTIVITY_TYPES:
            raise BadRequestError(
                "Invalid activity type. Choose Blog post, Email send, SMS send, or Social post.",
                code="INVALID_ACTIVITY_TYPE",
                fields={
                    "activity_type": (
                        "Must be one of: Blog post, Email send, SMS send, Social post."
                    ),
                },
            )

        if payload.activity_name != activity.activity_name:
            if self._activities.get_by_name(payload.activity_name, exclude_id=activity_id):
                raise ConflictError(
                    "An activity with this name already exists.",
                    code="ACTIVITY_NAME_EXISTS",
                )

        activity.activity_name = payload.activity_name
        activity.event_title = payload.activity_name[:100]
        activity.activity_type = normalized_type
        if payload.notes is not None:
            activity.description = payload.notes

        return self._activities.save(activity)

    def delete_activity(self, activity_id: uuid.UUID, *, actor_user_id: uuid.UUID | None = None) -> None:
        """Soft-delete an activity."""
        activity = self._activities.get_by_id(activity_id)
        if activity is None:
            raise NotFoundError("Activity not found.", code="ACTIVITY_NOT_FOUND")
        self._activities.soft_delete(activity)
        self._record_activity_audit(
            user_id=actor_user_id,
            action=f"Deleted activity {activity.activity_name}",
            action_type="Delete",
        )

    def _record_activity_audit(
        self,
        *,
        user_id: uuid.UUID | None,
        action: str,
        action_type: str,
    ) -> None:
        """Write an activity audit row when audit logging is configured."""
        if self._audit_logs is None:
            return
        self._audit_logs.record_safe(
            user_id=user_id,
            action=action,
            action_type=action_type,
            status="SUCCESS",
            system="marketing-calendar",
        )