"""Calendar note business logic."""

import uuid

from app.exceptions.domain import BadRequestError, ConflictError, NotFoundError
from app.models.calendar_note import CalendarNote
from app.models.user import User
from app.repositories.calendar_note_repository import CalendarNoteRepository
from app.repositories.user_repository import UserRepository
from app.schemas.calendar_note import (
    CalendarNoteCreateRequest,
    CalendarNoteUpdateRequest,
    MarketingNoteCreateRequest,
    MarketingNoteData,
    MarketingNoteListQuery,
    MarketingNoteUpdateRequest,
    format_note_author,
    format_note_date,
)
from app.services.audit_log_service import AuditLogService, audit_scope


class CalendarNoteService:
    """Use cases for marketing calendar notes."""

    def __init__(
        self,
        note_repository: CalendarNoteRepository,
        user_repository: UserRepository | None = None,
        audit_log_service: AuditLogService | None = None,
    ) -> None:
        self._notes = note_repository
        self._users = user_repository
        self._audit = audit_log_service

    def _to_marketing_data(
        self,
        note: CalendarNote,
        authors: dict[uuid.UUID, User] | None = None,
    ) -> MarketingNoteData:
        """Map a note to the monthly notes API DTO (``authors`` = preloaded users)."""
        author_user = None
        if note.created_by_id is not None:
            if authors is not None:
                author_user = authors.get(note.created_by_id)
            elif self._users is not None:
                author_user = self._users.get_by_id(note.created_by_id)
        return MarketingNoteData.from_note(
            note,
            author=format_note_author(author_user),
            date=format_note_date(note.created_at),
        )

    def create_note(
        self,
        payload: CalendarNoteCreateRequest,
        *,
        created_by_id: uuid.UUID | None,
    ) -> CalendarNote:
        """Create a note after duplicate-title checks (audited; actor = created_by_id)."""
        with audit_scope(
            self._audit,
            user_id=created_by_id,
            action=f"Created note {payload.title}",
            action_type="Create",
        ) as audit:
            if self._notes.get_by_title(payload.title):
                raise ConflictError(
                    "A note with this title already exists.",
                    code="NOTE_TITLE_EXISTS",
                )
            note = CalendarNote(
                title=payload.title,
                content=payload.content,
                created_by_id=created_by_id,
                is_active=True,
            )
            audit.stage()
            return self._notes.create(note)

    def update_note(
        self,
        note_id: uuid.UUID,
        payload: CalendarNoteUpdateRequest,
        *,
        actor_user_id: uuid.UUID | None = None,
    ) -> CalendarNote:
        """Update an existing note (audited)."""
        with audit_scope(
            self._audit,
            user_id=actor_user_id,
            action=f"Updated note {payload.title or note_id}",
            action_type="Update",
        ) as audit:
            note = self._apply_note_update(note_id, payload)
            audit.stage(f"Updated note {note.title}")
            return self._notes.save(note)

    def _apply_note_update(
        self,
        note_id: uuid.UUID,
        payload: CalendarNoteUpdateRequest,
    ) -> CalendarNote:
        """Validate and apply note changes (not yet committed)."""
        note = self._notes.get_by_id(note_id)
        if note is None:
            raise NotFoundError("Note not found.", code="NOTE_NOT_FOUND")
        if payload.title is None and payload.content is None:
            raise BadRequestError(
                "At least one of title or content must be provided.",
                code="VALIDATION_ERROR",
            )
        if payload.title is not None and payload.title != note.title:
            if self._notes.get_by_title(payload.title, exclude_id=note_id):
                raise ConflictError(
                    "A note with this title already exists.",
                    code="NOTE_TITLE_EXISTS",
                )
            note.title = payload.title
        if payload.content is not None:
            note.content = payload.content
        return note

    def delete_note(
        self,
        note_id: uuid.UUID,
        *,
        actor_user_id: uuid.UUID | None = None,
    ) -> None:
        """Soft-delete a note (audited)."""
        with audit_scope(
            self._audit,
            user_id=actor_user_id,
            action=f"Deleted note {note_id}",
            action_type="Delete",
        ) as audit:
            note = self._notes.get_by_id(note_id)
            if note is None:
                raise NotFoundError("Note not found.", code="NOTE_NOT_FOUND")
            audit.stage(f"Deleted note {note.title}")
            self._notes.soft_delete(note)

    def list_marketing_notes(
        self,
        query: MarketingNoteListQuery,
    ) -> tuple[list[MarketingNoteData], int]:
        """List notes for the monthly calendar notes screen."""
        rows, total = self._notes.list_active(
            search=query.search,
            offset=query.offset,
            limit=query.limit,
        )
        authors = self._notes.get_authors_by_ids(
            note.created_by_id for note in rows if note.created_by_id is not None
        )
        return [self._to_marketing_data(note, authors) for note in rows], total

    def create_marketing_note(
        self,
        payload: MarketingNoteCreateRequest,
        *,
        created_by_id: uuid.UUID | None,
    ) -> MarketingNoteData:
        """Create a note from the monthly notes API contract."""
        note = self.create_note(
            CalendarNoteCreateRequest(title=payload.title, content=payload.description),
            created_by_id=created_by_id,
        )
        return self._to_marketing_data(note)

    def update_marketing_note(
        self,
        note_id: uuid.UUID,
        payload: MarketingNoteUpdateRequest,
        *,
        actor_user_id: uuid.UUID | None = None,
    ) -> MarketingNoteData:
        """Update a note from the monthly notes API contract."""
        note = self.update_note(
            note_id,
            CalendarNoteUpdateRequest(title=payload.title, content=payload.description),
            actor_user_id=actor_user_id,
        )
        return self._to_marketing_data(note)