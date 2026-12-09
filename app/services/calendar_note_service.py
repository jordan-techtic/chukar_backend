"""Calendar note business logic."""

import uuid

from app.exceptions.domain import ConflictError, NotFoundError
from app.models.calendar_note import CalendarNote
from app.repositories.calendar_note_repository import CalendarNoteRepository
from app.schemas.calendar_note import NoteCreateRequest, NoteResponse, NoteUpdateRequest


class CalendarNoteService:
    """CRUD operations for calendar notes."""

    def __init__(self, repository: CalendarNoteRepository) -> None:
        self._repository = repository

    @staticmethod
    def _serialize(note: CalendarNote) -> NoteResponse:
        """Map ORM note to API response."""
        return NoteResponse(id=str(note.id), title=note.title, content=note.content)

    def create_note(self, payload: NoteCreateRequest) -> NoteResponse:
        """
        Create a calendar note.

        Raises:
            ConflictError: Duplicate note title.
        """
        if self._repository.exists_active_title(payload.title):
            raise ConflictError(
                message="A note with this title already exists.",
                code="NOTE_TITLE_ALREADY_EXISTS",
            )
        note = CalendarNote(title=payload.title, content=payload.content, is_active=True)
        created = self._repository.create(note)
        return self._serialize(created)

    def update_note(self, note_id: uuid.UUID, payload: NoteUpdateRequest) -> NoteResponse:
        """
        Update a calendar note.

        Raises:
            NotFoundError: Note not found.
            ConflictError: Duplicate title.
        """
        note = self._repository.get_active_by_id(note_id)
        if note is None:
            raise NotFoundError("Note not found.")

        new_title = payload.title if payload.title is not None else note.title
        if self._repository.exists_active_title(new_title, exclude_id=note.id):
            raise ConflictError(
                message="A note with this title already exists.",
                code="NOTE_TITLE_ALREADY_EXISTS",
            )
        if payload.title is not None:
            note.title = payload.title
        if payload.content is not None:
            note.content = payload.content

        updated = self._repository.save(note)
        return self._serialize(updated)

    def delete_note(self, note_id: uuid.UUID) -> None:
        """
        Soft-delete a note.

        Raises:
            NotFoundError: Note not found.
        """
        note = self._repository.get_active_by_id(note_id)
        if note is None:
            raise NotFoundError("Note not found.")
        self._repository.soft_delete(note)