"""Calendar note business logic."""

import uuid

from app.exceptions.domain import BadRequestError, ConflictError, NotFoundError
from app.models.calendar_note import CalendarNote
from app.repositories.calendar_note_repository import CalendarNoteRepository
from app.schemas.calendar_note import CalendarNoteCreateRequest, CalendarNoteUpdateRequest


class CalendarNoteService:
    """Use cases for marketing calendar notes."""

    def __init__(self, note_repository: CalendarNoteRepository) -> None:
        self._notes = note_repository

    def create_note(
        self,
        payload: CalendarNoteCreateRequest,
        *,
        created_by_id: uuid.UUID | None,
    ) -> CalendarNote:
        """Create a note after duplicate-title checks."""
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
        return self._notes.create(note)

    def update_note(
        self,
        note_id: uuid.UUID,
        payload: CalendarNoteUpdateRequest,
    ) -> CalendarNote:
        """Update an existing note."""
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
        return self._notes.save(note)

    def delete_note(self, note_id: uuid.UUID) -> None:
        """Soft-delete a note."""
        note = self._notes.get_by_id(note_id)
        if note is None:
            raise NotFoundError("Note not found.", code="NOTE_NOT_FOUND")
        self._notes.soft_delete(note)