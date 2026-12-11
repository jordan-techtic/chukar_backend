"""Calendar note persistence queries."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.calendar_note import CalendarNote


class CalendarNoteRepository:
    """Data access for calendar notes."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, note_id: uuid.UUID) -> CalendarNote | None:
        """Load an active note by id."""
        note = self._db.get(CalendarNote, note_id)
        if note is None or not note.is_active:
            return None
        return note

    def get_by_title(
        self,
        title: str,
        *,
        exclude_id: uuid.UUID | None = None,
    ) -> CalendarNote | None:
        """Load an active note with the same title."""
        stmt = select(CalendarNote).where(
            CalendarNote.title == title,
            CalendarNote.is_active.is_(True),
        )
        if exclude_id is not None:
            stmt = stmt.where(CalendarNote.id != exclude_id)
        return self._db.scalars(stmt).first()

    def create(self, note: CalendarNote) -> CalendarNote:
        """Persist a new note."""
        self._db.add(note)
        self._db.commit()
        self._db.refresh(note)
        return note

    def save(self, note: CalendarNote) -> CalendarNote:
        """Commit updates to a note."""
        self._db.add(note)
        self._db.commit()
        self._db.refresh(note)
        return note

    def soft_delete(self, note: CalendarNote) -> None:
        """Mark a note inactive."""
        note.is_active = False
        self._db.add(note)
        self._db.commit()