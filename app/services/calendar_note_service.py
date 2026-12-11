"""Calendar note business logic."""

import uuid

from app.exceptions.domain import BadRequestError, ConflictError, NotFoundError
from app.models.calendar_note import CalendarNote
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


class CalendarNoteService:
    """Use cases for marketing calendar notes."""

    def __init__(
        self,
        note_repository: CalendarNoteRepository,
        user_repository: UserRepository | None = None,
    ) -> None:
        self._notes = note_repository
        self._users = user_repository

    def _to_marketing_data(self, note: CalendarNote) -> MarketingNoteData:
        """Map a note to the monthly notes API DTO."""
        author_user = None
        if self._users is not None and note.created_by_id is not None:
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
        return [self._to_marketing_data(note) for note in rows], total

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
    ) -> MarketingNoteData:
        """Update a note from the monthly notes API contract."""
        note = self.update_note(
            note_id,
            CalendarNoteUpdateRequest(title=payload.title, content=payload.description),
        )
        return self._to_marketing_data(note)