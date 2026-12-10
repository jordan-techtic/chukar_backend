"""Calendar note business logic."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.exceptions.domain import NotFoundError
from app.models.calendar_note import CalendarNote
from app.models.user import User
from app.repositories.calendar_note_repository import CalendarNoteRepository
from app.schemas.calendar_note import (
    NoteCreateRequest,
    NoteListData,
    NoteResponse,
    NoteUpdateRequest,
)
from app.schemas.pagination import PaginationParams, build_pagination_meta


def format_author_display(user: User | None) -> str:
    """Build a short author label such as ``Emily R.`` for API responses."""
    if user is None:
        return "Unknown"
    first = (user.first_name or "").strip()
    last = (user.last_name or "").strip()
    if first and last:
        return f"{first} {last[0]}."
    if first:
        return first
    return user.email


class CalendarNoteService:
    """CRUD operations for marketing calendar notes."""

    def __init__(self, repository: CalendarNoteRepository) -> None:
        self._repository = repository

    @classmethod
    def from_session(cls, db: Session) -> CalendarNoteService:
        """Build a service backed by the request-scoped session."""
        return cls(CalendarNoteRepository(db))

    def _to_response(self, note: CalendarNote) -> NoteResponse:
        """Map ORM note to API response."""
        created_date = note.created_at.date() if note.created_at else note.created_at
        return NoteResponse(
            id=note.id,
            title=note.title,
            description=note.description,
            author=format_author_display(note.author),
            date=created_date,
        )

    def list_notes(
        self,
        *,
        search: str | None,
        pagination: PaginationParams,
    ) -> NoteListData:
        """Return paginated active notes with optional title/description search."""
        rows, total = self._repository.list_paginated(
            search=search,
            offset=pagination.offset,
            limit=pagination.limit,
        )
        meta = build_pagination_meta(total, pagination)
        responses = [self._to_response(row) for row in rows]
        return NoteListData.build(responses, meta)

    def create(self, payload: NoteCreateRequest, *, author: User) -> NoteResponse:
        """Create a calendar note linked to the authenticated author."""
        entity = CalendarNote(
            title=payload.title,
            description=payload.description,
            created_by_id=author.id,
            is_active=True,
        )
        saved = self._repository.create(entity)
        saved.author = author
        return self._to_response(saved)

    def update(self, note_id: uuid.UUID, payload: NoteUpdateRequest) -> NoteResponse:
        """Update an existing note.

        Raises:
            NotFoundError: Note not found or inactive.
        """
        note = self._repository.get_active_by_id(note_id)
        if note is None:
            raise NotFoundError("Note not found.")

        if payload.title is not None:
            note.title = payload.title
        if payload.description is not None:
            note.description = payload.description

        refreshed = self._repository.refresh(note)
        return self._to_response(refreshed)

    def delete(self, note_id: uuid.UUID) -> None:
        """Soft-delete a note.

        Raises:
            NotFoundError: Note not found.
        """
        note = self._repository.get_active_by_id(note_id)
        if note is None:
            raise NotFoundError("Note not found.")
        self._repository.soft_delete(note)