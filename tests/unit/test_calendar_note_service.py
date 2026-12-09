"""Unit tests for CalendarNoteService."""

import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.exceptions.domain import ConflictError, NotFoundError
from app.repositories.calendar_note_repository import CalendarNoteRepository
from app.schemas.calendar_note import NoteCreateRequest, NoteUpdateRequest
from app.services.calendar_note_service import CalendarNoteService


@pytest.fixture
def note_service() -> CalendarNoteService:
    """Service with sqlite memory DB."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    return CalendarNoteService(CalendarNoteRepository(session))


def test_create_note(note_service: CalendarNoteService) -> None:
    """Create note returns response."""
    created = note_service.create_note(
        NoteCreateRequest(title="Note 1", content="Content body"),
    )
    assert created.title == "Note 1"


def test_duplicate_note_title(note_service: CalendarNoteService) -> None:
    """Duplicate title raises conflict."""
    payload = NoteCreateRequest(title="Dup", content="Body")
    note_service.create_note(payload)
    with pytest.raises(ConflictError):
        note_service.create_note(payload)


def test_update_missing_note(note_service: CalendarNoteService) -> None:
    """Missing note returns not found."""
    with pytest.raises(NotFoundError):
        note_service.update_note(uuid.uuid4(), NoteUpdateRequest(content="x"))