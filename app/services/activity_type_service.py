"""Activity type creation business logic."""

from app.exceptions.domain import BadRequestError, ConflictError
from app.models.activity_type import ActivityType
from app.repositories.activity_type_repository import ActivityTypeRepository
from app.schemas.activity_type import ActivityTypeCreateRequest


class ActivityTypeService:
    """Use cases for marketing activity types."""

    def __init__(self, activity_type_repository: ActivityTypeRepository) -> None:
        self._activity_types = activity_type_repository

    def create_activity_type(self, payload: ActivityTypeCreateRequest) -> ActivityType:
        """Create an activity type after validation and uniqueness checks."""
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
        return self._activity_types.create(activity_type)