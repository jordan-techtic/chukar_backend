"""Unit tests for calendar note service."""

import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.exceptions.domain import ConflictError, NotFoundError
from app.models.calendar_note import CalendarNote
from app.repositories.calendar_note_repository import CalendarNoteRepository
from app.schemas.calendar_note import CalendarNoteCreateRequest, CalendarNoteUpdateRequest
from app.services.calendar_note_service import CalendarNoteService


@pytest.fixture
def note_service() -> tuple[CalendarNoteService, Session]:
    """Service backed by in-memory SQLite."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = session_factory()
    service = CalendarNoteService(CalendarNoteRepository(session))
    yield service, session
    session.close()
    Base.metadata.drop_all(engine)


def test_create_note_success(note_service: tuple[CalendarNoteService, Session]) -> None:
    """Valid payload creates a note."""
    service, _session = note_service
    note = service.create_note(
        CalendarNoteCreateRequest(title="Reminder", content="Ship assets."),
        created_by_id=None,
    )
    assert note.title == "Reminder"
    assert note.content == "Ship assets."


def test_create_note_duplicate(note_service: tuple[CalendarNoteService, Session]) -> None:
    """Duplicate title raises conflict."""
    service, session = note_service
    session.add(
        CalendarNote(title="Duplicate", content="x", is_active=True),
    )
    session.commit()

    with pytest.raises(ConflictError) as exc:
        service.create_note(
            CalendarNoteCreateRequest(title="Duplicate", content="y"),
            created_by_id=None,
        )
    assert exc.value.code == "NOTE_TITLE_EXISTS"


def test_update_note_not_found(note_service: tuple[CalendarNoteService, Session]) -> None:
    """Missing note raises not found."""
    service, _session = note_service
    with pytest.raises(NotFoundError) as exc:
        service.update_note(
            uuid.uuid4(),
            CalendarNoteUpdateRequest(title="New"),
        )
    assert exc.value.code == "NOTE_NOT_FOUND"