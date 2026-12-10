"""Unit tests for social post service."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.db.base import Base
from app.exceptions.domain import NotFoundError
from app.schemas.social_post import SocialPostCreateRequest, SocialPostUpdateRequest
from app.services.social_post_service import SocialPostService


@pytest.fixture
def db_session() -> Session:
    """In-memory database for social post tests."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()
    engine.dispose()


def test_create_and_get(db_session: Session) -> None:
    """Create post and retrieve by id."""
    service = SocialPostService.from_session(db_session)
    created = service.create(
        SocialPostCreateRequest(
            title="Event",
            content="Details",
            event_date="2024-01-15T12:00:00Z",
            image_url=None,
        )
    )
    db_session.commit()
    fetched = service.get(created.id)
    assert fetched.title == "Event"
    assert fetched.image is None


def test_update_and_delete(db_session: Session) -> None:
    """Update fields and soft-delete."""
    service = SocialPostService.from_session(db_session)
    created = service.create(
        SocialPostCreateRequest(
            title="Original",
            content="Body",
            event_date="2024-01-15T00:00:00Z",
        )
    )
    db_session.commit()

    updated = service.update(
        created.id,
        SocialPostUpdateRequest(
            title="Revised",
            content="New body",
            event_date="2024-02-01T00:00:00Z",
        ),
    )
    assert updated.title == "Revised"

    service.delete(created.id)
    db_session.commit()

    with pytest.raises(NotFoundError):
        service.get(created.id)


def test_get_missing_raises(db_session: Session) -> None:
    """Unknown id raises NotFoundError."""
    service = SocialPostService.from_session(db_session)
    with pytest.raises(NotFoundError):
        service.get(uuid.uuid4())