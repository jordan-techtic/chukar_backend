"""Calendar note persistence."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.calendar_note import CalendarNote


class CalendarNoteRepository:
    """Database access for calendar notes."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, note: CalendarNote) -> CalendarNote:
        """Persist a new note."""
        self._db.add(note)
        self._db.commit()
        self._db.refresh(note)
        return note

    def get_active_by_id(self, note_id: uuid.UUID) -> CalendarNote | None:
        """Return an active note by id."""
        note = self._db.get(CalendarNote, note_id)
        if note is None or not note.is_active:
            return None
        return note

    def exists_active_title(self, title: str, *, exclude_id: uuid.UUID | None = None) -> bool:
        """Return True when an active note with the title exists."""
        statement = select(CalendarNote.id).where(
            CalendarNote.title == title,
            CalendarNote.is_active.is_(True),
        )
        if exclude_id is not None:
            statement = statement.where(CalendarNote.id != exclude_id)
        return self._db.scalar(statement) is not None

    def soft_delete(self, note: CalendarNote) -> None:
        """Mark a note inactive."""
        note.is_active = False
        self._db.commit()

    def save(self, note: CalendarNote) -> CalendarNote:
        """Flush updates to a note."""
        self._db.commit()
        self._db.refresh(note)
        return note