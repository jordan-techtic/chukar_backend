"""Unit tests for activity type service."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.exceptions.domain import BadRequestError, ConflictError
from app.models.activity_type import ActivityType
from app.repositories.activity_type_repository import ActivityTypeRepository
from app.schemas.activity_type import ActivityTypeCreateRequest
from app.services.activity_type_service import ActivityTypeService


@pytest.fixture
def activity_type_service() -> tuple[ActivityTypeService, Session]:
    """Service backed by in-memory SQLite."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = session_factory()
    service = ActivityTypeService(ActivityTypeRepository(session))
    yield service, session
    session.close()
    Base.metadata.drop_all(engine)


def _valid_payload(**overrides: object) -> ActivityTypeCreateRequest:
    """Build a valid create payload."""
    data = {
        "activity_name": "Email Campaign",
        "description": "Newsletter",
        "email_subject_or_audience_notes": "Audience: Subscribers",
        "color": "#FF5733",
        "category": "Email",
    }
    data.update(overrides)
    return ActivityTypeCreateRequest(**data)


def test_create_activity_type_success(
    activity_type_service: tuple[ActivityTypeService, Session],
) -> None:
    """Valid payload creates an activity type."""
    service, _session = activity_type_service
    created = service.create_activity_type(_valid_payload())
    assert created.activity_name == "Email Campaign"
    assert created.color == "#FF5733"


def test_create_activity_type_duplicate(
    activity_type_service: tuple[ActivityTypeService, Session],
) -> None:
    """Duplicate name raises conflict."""
    service, session = activity_type_service
    session.add(
        ActivityType(
            activity_name="Email Campaign",
            description=None,
            email_subject_or_audience_notes=None,
            color="#000000",
            category=None,
            is_active=True,
        )
    )
    session.commit()

    with pytest.raises(ConflictError) as exc:
        service.create_activity_type(_valid_payload())
    assert exc.value.code == "ACTIVITY_TYPE_NAME_EXISTS"


def test_create_activity_type_email_notes_too_long(
    activity_type_service: tuple[ActivityTypeService, Session],
) -> None:
    """Notes longer than 255 characters return 400."""
    service, _session = activity_type_service
    long_notes = "x" * 256
    with pytest.raises(BadRequestError) as exc:
        service.create_activity_type(_valid_payload(email_subject_or_audience_notes=long_notes))
    assert exc.value.code == "FIELD_TOO_LONG"
    assert exc.value.status_code == 400