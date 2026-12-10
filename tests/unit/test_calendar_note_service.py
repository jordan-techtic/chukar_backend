"""Unit tests for calendar note service."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.security import hash_password
from app.db.base import Base
from app.exceptions.domain import NotFoundError
from app.models.user import User, UserRole
from app.schemas.calendar_note import NoteCreateRequest, NoteUpdateRequest
from app.schemas.pagination import PaginationParams
from app.services.calendar_note_service import CalendarNoteService


@pytest.fixture
def db_session() -> Session:
    """In-memory database with a seeded user."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    user = User(
        email="author@example.com",
        username="author@example.com",
        hashed_password=hash_password("Str0ng!Pass"),
        role=UserRole.marketing_team_member,
        first_name="Emily",
        last_name="Rivers",
        is_active=True,
    )
    session.add(user)
    session.commit()
    yield session
    session.close()
    engine.dispose()


def test_create_and_list_notes(db_session: Session) -> None:
    """Create note and list returns paginated data."""
    service = CalendarNoteService.from_session(db_session)
    user = db_session.scalars(select(User)).one()
    created = service.create(
        NoteCreateRequest(title="Note Title", description="Note Description"),
        author=user,
    )
    db_session.commit()
    assert created.title == "Note Title"
    assert created.author == "Emily R."

    listed = service.list_notes(search=None, pagination=PaginationParams(page=1, limit=20))
    assert listed.total_count == 1
    assert listed.notes[0].id == created.id


def test_update_not_found(db_session: Session) -> None:
    """Updating unknown id raises NotFoundError."""
    service = CalendarNoteService.from_session(db_session)
    with pytest.raises(NotFoundError):
        service.update(uuid.uuid4(), NoteUpdateRequest(title="New"))