"""Activity type creation business logic."""

import uuid
from collections.abc import Callable

from app.exceptions.domain import BadRequestError, ConflictError
from app.models.activity_type import ActivityType
from app.repositories.activity_type_repository import ActivityTypeRepository
from app.schemas.activity_type import ActivityTypeCreateRequest
from app.services.audit_log_service import AuditLogService, audit_scope

StageFn = Callable[..., None]


class ActivityTypeService:
    """Use cases for marketing activity types."""

    def __init__(
        self,
        activity_type_repository: ActivityTypeRepository,
        audit_log_service: AuditLogService | None = None,
    ) -> None:
        self._activity_types = activity_type_repository
        self._audit = audit_log_service

    def create_activity_type(
        self,
        payload: ActivityTypeCreateRequest,
        *,
        actor_user_id: uuid.UUID | None = None,
    ) -> ActivityType:
        """Create an activity type after validation and uniqueness checks (audited)."""
        with audit_scope(
            self._audit,
            user_id=actor_user_id,
            action=f"Created activity type {payload.activity_name}",
            action_type="Create",
        ) as audit:
            return self._create(payload, audit.stage)

    def _create(self, payload: ActivityTypeCreateRequest, stage: StageFn) -> ActivityType:
        if (
            payload.email_subject_or_audience_notes is not None
            and len(payload.email_subject_or_audience_notes) > 255
        ):
            raise BadRequestError(
                "Email subject or audience notes must be at most 255 characters.",
                code="FIELD_TOO_LONG",
                fields={
                    "email_subject_or_audience_notes": "Maximum length is 255 characters.",
                },
            )

        if self._activity_types.get_by_name(payload.activity_name):
            raise ConflictError(
                "An activity type with this name already exists.",
                code="ACTIVITY_TYPE_NAME_EXISTS",
            )

        activity_type = ActivityType(
            activity_name=payload.activity_name,
            description=payload.description,
            email_subject_or_audience_notes=payload.email_subject_or_audience_notes,
            color=payload.color,
            category=payload.category,
            is_active=True,
        )
        stage()
        return self._activity_types.create(activity_type)