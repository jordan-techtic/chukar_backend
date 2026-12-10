"""Unit tests for activity type catalog service."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.exceptions.domain import BadRequestError, ConflictError
from app.schemas.activity_type_catalog import ActivityTypeCreateRequest
from app.services.activity_type_catalog_service import ActivityTypeCatalogService


@pytest.fixture
def db_session() -> Session:
    """In-memory database session for service tests."""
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


def test_create_maps_fields(db_session: Session) -> None:
    """Service persists and maps all create fields."""
    service = ActivityTypeCatalogService.from_session(db_session)
    payload = ActivityTypeCreateRequest(
        activity_name="Email Campaign",
        description="Monthly newsletter.",
        email_subject_or_audience_notes="Audience: Subscribers",
        color="#ff5733",
        category="Email",
    )
    result = service.create(payload)
    db_session.commit()
    assert result.activity_name == "Email Campaign"
    assert result.color == "#FF5733"
    assert result.name == "Email Campaign"
    assert isinstance(result.id, uuid.UUID)


def test_duplicate_activity_name_conflict(db_session: Session) -> None:
    """Duplicate names raise ConflictError."""
    service = ActivityTypeCatalogService.from_session(db_session)
    payload = ActivityTypeCreateRequest(
        activity_name="Duplicate",
        color="#AABBCC",
    )
    service.create(payload)
    db_session.commit()
    with pytest.raises(ConflictError) as exc_info:
        service.create(payload)
    assert exc_info.value.code == "ACTIVITY_TYPE_NAME_ALREADY_EXISTS"


def test_email_subject_max_length_bad_request(db_session: Session) -> None:
    """Notes longer than 255 characters raise BadRequestError (400)."""
    service = ActivityTypeCatalogService.from_session(db_session)
    payload = ActivityTypeCreateRequest(
        activity_name="Long notes",
        color="#AABBCC",
        email_subject_or_audience_notes="x" * 256,
    )
    with pytest.raises(BadRequestError) as exc_info:
        service.create(payload)
    assert exc_info.value.code == "EMAIL_SUBJECT_TOO_LONG"