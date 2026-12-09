"""Unit tests for ActivityService."""

import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.exceptions.domain import BadRequestError, ConflictError
from app.repositories.activity_repository import ActivityRepository
from app.schemas.activity import ActivityCreateRequest, ActivityUpdateRequest
from app.schemas.pagination import PaginationParams
from app.services.activity_service import ActivityService


@pytest.fixture
def activity_service() -> ActivityService:
    """Service backed by in-memory sqlite."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    return ActivityService(ActivityRepository(session))


def _valid_request(**overrides: object) -> ActivityCreateRequest:
    """Build a valid create request."""
    data = {
        "activity_name": "Launch",
        "event_title": "Launch",
        "event_subtitle": "Wave 1",
        "activity_type": "Event",
        "description": "Event plan",
        "end_date": "2026-05-01",
    }
    data.update(overrides)
    return ActivityCreateRequest(**data)


def test_create_activity_success(activity_service: ActivityService) -> None:
    """Valid payload returns serialized activity."""
    result = activity_service.create_activity(_valid_request())
    assert result.activity_name == "Launch"
    assert result.end_date == "2026-05-01"


def test_invalid_activity_type(activity_service: ActivityService) -> None:
    """Unknown type raises bad request."""
    with pytest.raises(BadRequestError) as exc_info:
        activity_service.create_activity(_valid_request(activity_type="Unknown"))
    assert exc_info.value.code == "INVALID_ACTIVITY_TYPE"


def test_invalid_end_date(activity_service: ActivityService) -> None:
    """Bad date raises bad request."""
    with pytest.raises(BadRequestError) as exc_info:
        activity_service.create_activity(_valid_request(end_date="31-12-2026"))
    assert exc_info.value.code == "INVALID_END_DATE"


def test_duplicate_event_title(activity_service: ActivityService) -> None:
    """Duplicate event title raises conflict."""
    activity_service.create_activity(_valid_request())
    with pytest.raises(ConflictError) as exc_info:
        activity_service.create_activity(
            _valid_request(activity_name="Other", end_date="2026-06-01"),
        )
    assert exc_info.value.code == "EVENT_TITLE_ALREADY_EXISTS"


def test_create_monthly_activity(activity_service: ActivityService) -> None:
    """Monthly calendar create stores name and date_range."""
    result = activity_service.create_activity(
        ActivityCreateRequest(name="Balloon Rally", date_range="Sep 1 - 30"),
    )
    assert result.name == "Balloon Rally"
    listed = activity_service.list_activities(
        search="Balloon",
        pagination=PaginationParams(page=1, limit=20),
        sort="name",
    )
    assert listed.total_count == 1


def test_update_monthly_activity(activity_service: ActivityService) -> None:
    """Update changes date_range."""
    created = activity_service.create_activity(
        ActivityCreateRequest(name="Edit Me", date_range="Sep 1 - 13"),
    )
    updated = activity_service.update_activity(
        uuid.UUID(created.id),
        ActivityUpdateRequest(name="Edit Me", date_range="Sep 1 - 30", description="Note"),
    )
    assert updated.date_range == "Sep 1 - 30"