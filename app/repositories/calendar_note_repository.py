"""Calendar note persistence."""

from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.calendar_note import CalendarNote


class CalendarNoteRepository:
    """Database access for calendar notes."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, note: CalendarNote) -> CalendarNote:
        """Persist a new note."""
        self._db.add(note)
        self._db.flush()
        self._db.refresh(note)
        return note

    def get_active_by_id(self, note_id: uuid.UUID) -> CalendarNote | None:
        """Return an active note by id."""
        stmt = (
            select(CalendarNote)
            .options(joinedload(CalendarNote.author))
            .where(
                CalendarNote.id == note_id,
                CalendarNote.is_active.is_(True),
            )
        )
        return self._db.scalars(stmt).first()

    def list_paginated(
        self,
        *,
        search: str | None,
        offset: int,
        limit: int,
    ) -> tuple[list[CalendarNote], int]:
        """List active notes with optional search and pagination."""
        filters = [CalendarNote.is_active.is_(True)]
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    CalendarNote.title.ilike(pattern),
                    CalendarNote.description.ilike(pattern),
                ),
            )

        count_stmt = select(func.count()).select_from(CalendarNote).where(*filters)
        total = self._db.scalar(count_stmt) or 0

        stmt = (
            select(CalendarNote)
            .options(joinedload(CalendarNote.author))
            .where(*filters)
            .order_by(CalendarNote.created_at.desc(), CalendarNote.id.desc())
            .offset(offset)
            .limit(limit)
        )
        rows = list(self._db.scalars(stmt).all())
        return rows, int(total)

    def refresh(self, note: CalendarNote) -> CalendarNote:
        """Flush pending changes and reload the note."""
        self._db.flush()
        self._db.refresh(note)
        return note

    def soft_delete(self, note: CalendarNote) -> None:
        """Mark a note inactive."""
        note.is_active = False
        self._db.flush()