"""Activity type catalog business logic."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.exceptions.domain import BadRequestError, ConflictError
from app.models.activity_type_catalog import ActivityTypeCatalog
from app.repositories.activity_type_catalog_repository import (
    ActivityTypeCatalogRepository,
)
from app.schemas.activity_type_catalog import (
    ActivityTypeCreateRequest,
    ActivityTypeResponse,
)

EMAIL_SUBJECT_MAX_LENGTH = 255


class ActivityTypeCatalogService:
    """Create and manage user-defined marketing activity types."""

    def __init__(self, repository: ActivityTypeCatalogRepository) -> None:
        self._repository = repository

    @classmethod
    def from_session(cls, db: Session) -> ActivityTypeCatalogService:
        """Build a service backed by the request-scoped session."""
        return cls(ActivityTypeCatalogRepository(db))

    def _to_response(self, entity: ActivityTypeCatalog) -> ActivityTypeResponse:
        """Map ORM entity to API response."""
        return ActivityTypeResponse.from_entity(
            entity_id=entity.id,
            activity_name=entity.activity_name,
            description=entity.description,
            email_subject_or_audience_notes=entity.email_subject_or_audience_notes,
            color=entity.color,
            category=entity.category,
        )

    def create(self, payload: ActivityTypeCreateRequest) -> ActivityTypeResponse:
        """Create an activity type with a unique name.

        Raises:
            BadRequestError: When email subject/audience notes exceed 255 characters.
            ConflictError: When activity_name is already used.
        """
        notes = payload.email_subject_or_audience_notes
        if notes is not None and len(notes) > EMAIL_SUBJECT_MAX_LENGTH:
            raise BadRequestError(
                "Email subject or audience notes must be at most 255 characters.",
                code="EMAIL_SUBJECT_TOO_LONG",
            )

        if self._repository.exists_active_by_name(payload.activity_name):
            raise ConflictError(
                "An activity type with this name already exists.",
                code="ACTIVITY_TYPE_NAME_ALREADY_EXISTS",
            )

        entity = ActivityTypeCatalog(
            activity_name=payload.activity_name,
            description=payload.description,
            email_subject_or_audience_notes=notes,
            color=payload.color,
            category=payload.category,
            is_active=True,
        )
        saved = self._repository.create(entity)
        return self._to_response(saved)