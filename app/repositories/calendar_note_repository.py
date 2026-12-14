"""Calendar note persistence queries."""

import uuid
from collections.abc import Iterable

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.calendar_note import CalendarNote
from app.models.user import User
from app.utils.like import LIKE_ESCAPE_CHAR, like_contains_pattern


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

    def list_active(
        self,
        *,
        search: str | None,
        offset: int,
        limit: int,
    ) -> tuple[list[CalendarNote], int]:
        """Return paginated active notes and total count."""
        filters = [CalendarNote.is_active.is_(True)]
        if search and search.strip():
            pattern = like_contains_pattern(search)
            filters.append(
                or_(
                    CalendarNote.title.ilike(pattern, escape=LIKE_ESCAPE_CHAR),
                    CalendarNote.content.ilike(pattern, escape=LIKE_ESCAPE_CHAR),
                )
            )

        count_stmt = select(func.count()).select_from(CalendarNote).where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        stmt = (
            select(CalendarNote)
            .where(*filters)
            .order_by(CalendarNote.created_at.desc(), CalendarNote.id.asc())
            .offset(offset)
            .limit(limit)
        )
        rows = list(self._db.scalars(stmt).all())
        return rows, total
    def get_authors_by_ids(self, user_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, User]:
        """Load note authors in a single ``IN`` query (avoids N+1 per note)."""
        ids = {user_id for user_id in user_ids if user_id is not None}
        if not ids:
            return {}
        stmt = select(User).where(User.id.in_(ids))
        return {user.id: user for user in self._db.scalars(stmt)}
