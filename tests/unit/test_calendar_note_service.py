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
from app.schemas.calendar_note import (
    CalendarNoteCreateRequest,
    CalendarNoteUpdateRequest,
    MarketingNoteCreateRequest,
    MarketingNoteListQuery,
)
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


def test_list_marketing_notes(note_service: tuple[CalendarNoteService, Session]) -> None:
    """List returns paginated marketing note DTOs."""
    service, session = note_service
    session.add(
        CalendarNote(title="One", content="Body one", is_active=True),
    )
    session.add(
        CalendarNote(title="Two", content="Body two", is_active=True),
    )
    session.commit()

    rows, total = service.list_marketing_notes(MarketingNoteListQuery(page=1, limit=10))
    assert total == 2
    assert len(rows) == 2
    assert rows[0].description in {"Body one", "Body two"}


def test_create_marketing_note_maps_description(
    note_service: tuple[CalendarNoteService, Session],
) -> None:
    """Marketing create maps description to stored content."""
    service, _session = note_service
    data = service.create_marketing_note(
        MarketingNoteCreateRequest(title="T", description="D"),
        created_by_id=None,
    )
    assert data.title == "T"
    assert data.description == "D"