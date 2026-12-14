"""Marketing activity business logic."""

import uuid
from datetime import UTC, date, datetime

from sqlalchemy.exc import IntegrityError

from app.exceptions.domain import AppError, BadRequestError, ConflictError, NotFoundError
from app.models.activity import Activity
from app.repositories.activity_repository import ActivityRepository
from app.schemas.activity import (
    BUILTIN_ACTIVITY_TYPES,
    DEFAULT_ACTIVITY_TYPE,
    ActivityCreateRequest,
    ActivityListQuery,
    ActivityUpdateRequest,
)
from app.services.activity_notification_service import ActivityNotificationService
from app.services.audit_log_service import AuditLogService
from app.utils.campaign_code import generate_unique_campaign_code
from app.utils.date_range import derive_sort_end_date
from app.utils.datetime_parse import parse_iso_date, parse_iso_datetime

# Generated campaign codes are retried this many times when a concurrent insert
# grabs the same code between our existence check and the commit.
_GENERATED_CODE_COMMIT_ATTEMPTS = 3


def _utc_today() -> date:
    """Current calendar date in UTC."""
    return datetime.now(UTC).date()


def _required(value: str | None, field: str) -> str:
    """Return a value the request schema guarantees, or raise a 422 if it is missing."""
    if value is None or value == "":
        raise AppError(
            f"{field} is required.",
            status_code=422,
            code="VALIDATION_ERROR",
            fields={field: "Field required."},
        )
    return value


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

    # ------------------------------------------------------------------ create

    def create_activity(
        self,
        payload: ActivityCreateRequest,
        *,
        created_by_id: uuid.UUID | None,
    ) -> Activity:
        """Create an activity after validation and uniqueness checks."""
        contract = payload.contract()
        if contract == "calendar":
            activity = self._create_calendar_activity(payload, created_by_id=created_by_id)
        elif contract == "annual":
            activity = self._create_annual_date_activity(payload, created_by_id=created_by_id)
        elif contract == "campaign":
            activity = self._create_campaign_activity(payload, created_by_id=created_by_id)
        elif contract == "event_popup":
            activity = self._create_event_popup_activity(payload, created_by_id=created_by_id)
        elif contract == "manage":
            activity = self._create_manage_activity(payload, created_by_id=created_by_id)
        else:
            activity = self._create_popup_activity(payload, created_by_id=created_by_id)

        # Non-blocking side effect (e.g. SendGrid for "Email send"), for every contract.
        self._notifications.notify_activity_created(activity)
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
        """Create via monthly-calendar name/date_range contract (CF-311)."""
        name = _required(payload.activity_name, "name")
        date_range = _required(payload.date_range, "date_range")
        event_title = _required(payload.event_title, "event_title")
        activity_type = self._resolve_activity_type(
            payload.activity_type or DEFAULT_ACTIVITY_TYPE,
        )
        if self._activities.get_by_name(name):
            raise ConflictError(
                "An activity with this name already exists.",
                code="ACTIVITY_NAME_EXISTS",
            )
        end = self._end_date_from_range(date_range)
        self._ensure_unique(
            activity_name=name,
            event_title=event_title,
            end_date=end,
            campaign_code=payload.campaign_code,
        )
        activity = Activity(
            activity_name=name,
            date_range=date_range,
            event_title=event_title,
            event_subtitle=payload.event_subtitle or "",
            activity_type=activity_type,
            description=payload.description or "",
            end_date=end,
            campaign_code=payload.campaign_code,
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
        """Create via annual-calendar title/date contract (CF-313)."""
        title = _required(payload.title, "title")
        scheduled = self._parse_annual_date(_required(payload.date, "date"))
        event_title = payload.event_title or title
        activity_type = self._resolve_activity_type(
            payload.activity_type or DEFAULT_ACTIVITY_TYPE,
        )
        if self._activities.get_by_title_on_date(event_title, scheduled):
            raise ConflictError(
                "An activity with this title already exists.",
                code="ACTIVITY_NAME_EXISTS",
            )
        self._ensure_unique(
            activity_name=title,
            event_title=event_title,
            end_date=scheduled,
            campaign_code=payload.campaign_code,
            conflict_code="ACTIVITY_NAME_EXISTS",
        )

        activity = Activity(
            activity_name=title,
            date_range=scheduled.isoformat(),
            event_title=event_title,
            event_subtitle=payload.event_subtitle or "",
            activity_type=activity_type,
            description=payload.description or "",
            end_date=scheduled,
            scheduled_date=scheduled,
            campaign_code=payload.campaign_code,
            created_by_id=created_by_id,
            is_active=True,
        )
        if payload.campaign_code:
            return self._activities.create(activity)
        return self._create_with_generated_code(activity, scheduled)

    def _create_campaign_activity(
        self,
        payload: ActivityCreateRequest,
        *,
        created_by_id: uuid.UUID | None,
    ) -> Activity:
        """Create a campaign-scoped marketing activity (scheduled today, UTC)."""
        campaign_code = _required(payload.campaign_code, "campaign_code")
        title = _required(payload.title, "title")
        event_title = payload.event_title or title
        activity_type = self._resolve_activity_type(
            payload.activity_type or DEFAULT_ACTIVITY_TYPE,
        )
        scheduled = _utc_today()
        self._ensure_unique(
            activity_name=title,
            event_title=event_title,
            end_date=scheduled,
            campaign_code=campaign_code,
        )
        activity = Activity(
            activity_name=title,
            date_range=scheduled.isoformat(),
            event_title=event_title,
            event_subtitle=payload.event_subtitle or "",
            activity_type=activity_type,
            description=payload.description or "",
            end_date=scheduled,
            scheduled_date=scheduled,
            campaign_code=campaign_code,
            created_by_id=created_by_id,
            is_active=True,
        )
        return self._activities.create(activity)

    def _create_event_popup_activity(
        self,
        payload: ActivityCreateRequest,
        *,
        created_by_id: uuid.UUID | None,
    ) -> Activity:
        """Create via CF-315 event_title / event_subtitle / activity_type contract."""
        event_title = _required(payload.event_title, "event_title")
        event_subtitle = _required(payload.event_subtitle, "event_subtitle")
        activity_type = self._resolve_activity_type(
            _required(payload.activity_type, "activity_type"),
            status_code=400,
        )
        end = self._parse_end_date(payload.end_date) if payload.end_date else _utc_today()
        if self._activities.get_by_event_title(event_title):
            raise ConflictError(
                "An activity with this event title already exists.",
                code="ACTIVITY_ALREADY_EXISTS",
            )
        self._ensure_unique(
            activity_name=event_title,
            event_title=event_title,
            end_date=end,
            campaign_code=payload.campaign_code,
        )
        activity = Activity(
            activity_name=event_title,
            date_range=end.isoformat(),
            event_title=event_title,
            event_subtitle=event_subtitle,
            activity_type=activity_type,
            description=payload.description or "",
            end_date=end,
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
        """Create via manage-activity screen contract (CF-318)."""
        name = _required(payload.activity_name, "activity_name")
        event_title = _required(payload.event_title, "event_title")
        activity_type = self._resolve_activity_type(
            _required(payload.activity_type, "activity_type"),
        )
        if self._activities.get_by_name(name):
            raise ConflictError(
                "An activity with this name already exists.",
                code="ACTIVITY_NAME_EXISTS",
            )
        scheduled = _utc_today()
        self._ensure_unique(
            activity_name=name,
            event_title=event_title,
            end_date=scheduled,
            campaign_code=payload.campaign_code,
        )
        activity = Activity(
            activity_name=name,
            date_range=scheduled.isoformat(),
            event_title=event_title,
            event_subtitle=payload.event_subtitle or "",
            activity_type=activity_type,
            description=payload.description or "",
            end_date=scheduled,
            scheduled_date=scheduled,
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
        """Create via create-activity-popup contract (CF-315)."""
        name = _required(payload.activity_name, "activity_name")
        description = _required(payload.description, "description")
        event_title = _required(payload.event_title, "event_title")
        activity_type = self._resolve_activity_type(
            _required(payload.activity_type, "activity_type"),
            status_code=400,
        )
        end = self._parse_end_date(_required(payload.end_date, "end_date"))
        self._ensure_unique(
            activity_name=name,
            event_title=event_title,
            end_date=end,
            campaign_code=payload.campaign_code,
        )
        activity = Activity(
            activity_name=name,
            date_range=end.isoformat(),
            event_title=event_title,
            event_subtitle=payload.event_subtitle or "",
            activity_type=activity_type,
            description=description,
            end_date=end,
            campaign_code=payload.campaign_code,
            created_by_id=created_by_id,
            is_active=True,
        )
        return self._activities.create(activity)

    # ------------------------------------------------------------------ read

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

    # ------------------------------------------------------------------ update

    def update_activity(
        self,
        activity_id: uuid.UUID,
        payload: ActivityUpdateRequest,
        *,
        actor_user_id: uuid.UUID | None = None,
    ) -> Activity:
        """Update an activity (monthly calendar, manage-activity or annual contract)."""
        activity = self.get_activity(activity_id)
        contract = payload.contract()
        if contract == "calendar":
            activity = self._update_calendar_activity(activity, payload)
        elif contract == "manage":
            activity = self._update_manage_activity(activity, payload)
        elif contract == "annual":
            activity = self._update_annual_activity(activity, payload)
        else:
            raise AppError(
                "Unrecognized update payload.",
                status_code=422,
                code="VALIDATION_ERROR",
            )
        self._record_activity_audit(
            user_id=actor_user_id,
            action=f"Updated activity {activity.activity_name}",
            action_type="Update",
        )
        return activity

    def _update_calendar_activity(
        self,
        activity: Activity,
        payload: ActivityUpdateRequest,
    ) -> Activity:
        """Update an activity for the monthly calendar profile menu."""
        name = _required(payload.name, "name")
        date_range = _required(payload.date_range, "date_range")
        event_title = _required(payload.event_title, "event_title")
        activity_type = (
            self._resolve_activity_type(payload.activity_type)
            if payload.activity_type
            else activity.activity_type
        )
        if name != activity.activity_name and self._activities.get_by_name(
            name, exclude_id=activity.id
        ):
            raise ConflictError(
                "An activity with this name already exists.",
                code="ACTIVITY_NAME_EXISTS",
            )
        end = self._end_date_from_range(date_range)
        self._ensure_unique(
            activity_name=name,
            event_title=event_title,
            end_date=end,
            campaign_code=None,
            exclude_id=activity.id,
        )

        activity.activity_name = name
        activity.event_title = event_title
        activity.date_range = date_range
        activity.end_date = end
        activity.activity_type = activity_type
        if payload.description is not None:
            activity.description = payload.description
        return self._activities.save(activity)

    def _update_manage_activity(
        self,
        activity: Activity,
        payload: ActivityUpdateRequest,
    ) -> Activity:
        """Update manage-activity screen row (CF-318)."""
        name = _required(payload.activity_name, "activity_name")
        event_title = _required(payload.event_title, "event_title")
        activity_type = self._resolve_activity_type(
            _required(payload.activity_type, "activity_type"),
        )
        if name != activity.activity_name and self._activities.get_by_name(
            name, exclude_id=activity.id
        ):
            raise ConflictError(
                "An activity with this name already exists.",
                code="ACTIVITY_NAME_EXISTS",
            )
        self._ensure_unique(
            activity_name=name,
            event_title=event_title,
            end_date=activity.end_date,
            campaign_code=None,
            exclude_id=activity.id,
            conflict_code="ACTIVITY_NAME_EXISTS",
        )

        activity.activity_name = name
        activity.event_title = event_title
        activity.activity_type = activity_type
        # `notes` wins; `description` is accepted as an alias when notes are omitted.
        text = payload.notes if payload.notes is not None else payload.description
        if text is not None:
            activity.description = text
        return self._activities.save(activity)

    def _update_annual_activity(
        self,
        activity: Activity,
        payload: ActivityUpdateRequest,
    ) -> Activity:
        """Partial update via the annual calendar title/description/date contract (CF-313)."""
        name = payload.title or activity.activity_name
        event_title = payload.event_title or payload.title or activity.event_title
        scheduled = self._parse_annual_date(payload.date) if payload.date else None
        end = scheduled or activity.end_date
        activity_type = (
            self._resolve_activity_type(payload.activity_type)
            if payload.activity_type
            else activity.activity_type
        )
        if payload.title and self._activities.get_by_title_on_date(
            event_title, end, exclude_id=activity.id
        ):
            raise ConflictError(
                "An activity with this title already exists.",
                code="ACTIVITY_NAME_EXISTS",
            )
        self._ensure_unique(
            activity_name=name,
            event_title=event_title,
            end_date=end,
            campaign_code=None,
            exclude_id=activity.id,
            conflict_code="ACTIVITY_NAME_EXISTS",
        )

        activity.activity_name = name
        activity.event_title = event_title
        activity.activity_type = activity_type
        if scheduled is not None:
            activity.end_date = scheduled
            activity.scheduled_date = scheduled
            activity.date_range = scheduled.isoformat()
        if payload.description is not None:
            activity.description = payload.description
        return self._activities.save(activity)

    # ------------------------------------------------------------------ delete

    def delete_activity(
        self, activity_id: uuid.UUID, *, actor_user_id: uuid.UUID | None = None
    ) -> None:
        """Soft-delete an activity."""
        activity = self.get_activity(activity_id)
        self._activities.soft_delete(activity)
        self._record_activity_audit(
            user_id=actor_user_id,
            action=f"Deleted activity {activity.activity_name}",
            action_type="Delete",
        )

    # ------------------------------------------------------------------ helpers

    def _resolve_activity_type(self, value: str, *, status_code: int = 422) -> str:
        """
        Validate ``value`` against the allowed activity types and return its canonical name.

        Allowed = active rows of ``activity_types`` plus the built-in types (kept for
        backward compatibility; they are also the fallback when the table is empty).
        Matching is case-insensitive. CF-315 popup contracts report 400 per their
        acceptance criteria; every other contract reports 422 (CF-318).
        """
        normalized = value.strip()
        allowed = list(self._activities.list_active_activity_type_names())
        allowed.extend(sorted(BUILTIN_ACTIVITY_TYPES))
        by_key: dict[str, str] = {}
        for name in allowed:
            by_key.setdefault(name.casefold(), name)
        canonical = by_key.get(normalized.casefold())
        if canonical is None:
            choices = ", ".join(sorted(set(by_key.values())))
            fields = {"activity_type": f"Must be one of: {choices}."}
            if status_code == 400:
                raise BadRequestError(
                    "Invalid activity type.",
                    code="INVALID_ACTIVITY_TYPE",
                    fields=fields,
                )
            raise AppError(
                "Invalid activity type.",
                status_code=status_code,
                code="INVALID_ACTIVITY_TYPE",
                fields=fields,
            )
        return canonical

    def _ensure_unique(
        self,
        *,
        activity_name: str,
        event_title: str,
        end_date: date,
        campaign_code: str | None,
        exclude_id: uuid.UUID | None = None,
        conflict_code: str = "ACTIVITY_ALREADY_EXISTS",
    ) -> None:
        """
        Enforce the DB uniqueness rules among active rows.

        Keys: ``(activity_name, end_date)``, ``(event_title, end_date)`` and
        ``campaign_code``.
        """
        if campaign_code and self._activities.get_by_campaign_code(
            campaign_code, exclude_id=exclude_id
        ):
            raise ConflictError(
                "An activity with this campaign code already exists.",
                code="ACTIVITY_CAMPAIGN_CODE_EXISTS",
            )
        if self._activities.find_conflict(
            activity_name=activity_name,
            event_title=event_title,
            end_date=end_date,
            exclude_id=exclude_id,
        ):
            raise ConflictError(
                "An activity with this title or name already exists for the selected end date.",
                code=conflict_code,
            )

    def _create_with_generated_code(self, activity: Activity, activity_date: date) -> Activity:
        """Assign a generated unique campaign code and insert, retrying on collision."""
        for attempt in range(_GENERATED_CODE_COMMIT_ATTEMPTS):
            activity.campaign_code = generate_unique_campaign_code(
                activity_date=activity_date,
                is_taken=self._activities.campaign_code_in_use,
            )
            try:
                return self._activities.create(activity)
            except IntegrityError:
                lost_race = self._activities.campaign_code_in_use(activity.campaign_code)
                if not lost_race or attempt == _GENERATED_CODE_COMMIT_ATTEMPTS - 1:
                    raise
        raise RuntimeError("unreachable")  # pragma: no cover

    @staticmethod
    def _end_date_from_range(date_range: str) -> date:
        """Resolve the stored end_date of a (schema-validated) date_range label."""
        try:
            return derive_sort_end_date(date_range)
        except ValueError as exc:
            raise AppError(
                str(exc),
                status_code=422,
                code="INVALID_DATE_RANGE",
                fields={"date_range": str(exc)},
            ) from exc

    @staticmethod
    def _parse_end_date(value: str) -> date:
        """Parse a popup end_date (400 per CF-315 acceptance criteria)."""
        try:
            return parse_iso_date(value.strip())
        except ValueError as exc:
            raise BadRequestError(
                "Invalid end date format. Use ISO 8601 YYYY-MM-DD.",
                code="INVALID_END_DATE",
                fields={"end_date": "Invalid date format."},
            ) from exc

    @staticmethod
    def _parse_annual_date(value: str) -> date:
        """Parse an annual-calendar ISO 8601 date/datetime to a calendar date."""
        try:
            return parse_iso_datetime(value.strip()).date()
        except ValueError as exc:
            raise AppError(
                "Invalid date format. Use ISO 8601.",
                status_code=422,
                code="INVALID_DATE",
                fields={"date": "Invalid datetime format."},
            ) from exc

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
