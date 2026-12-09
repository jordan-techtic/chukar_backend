"""Unit tests for CalendarEventService."""

import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.exceptions.domain import ConflictError, NotFoundError
from app.repositories.calendar_event_repository import CalendarEventRepository
from app.schemas.calendar_event import EventCreateRequest, EventUpdateRequest
from app.schemas.pagination import PaginationParams
from app.services.calendar_event_service import CalendarEventService


@pytest.fixture
def event_service() -> CalendarEventService:
    """Service with sqlite memory DB."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    return CalendarEventService(CalendarEventRepository(session))


def _create_payload(title: str = "Event A") -> EventCreateRequest:
    return EventCreateRequest(
        title=title,
        start_date="2026-01-01T09:00:00Z",
        end_date="2026-01-01T17:00:00Z",
        description="Desc",
    )


def test_create_and_list(event_service: CalendarEventService) -> None:
    """Create event and list with pagination."""
    event_service.create_event(_create_payload())
    result = event_service.list_events(
        search=None,
        start_date=None,
        end_date=None,
        pagination=PaginationParams(page=1, limit=20),
    )
    assert result.total_count == 1


def test_duplicate_create_conflict(event_service: CalendarEventService) -> None:
    """Duplicate title/start raises conflict."""
    event_service.create_event(_create_payload())
    with pytest.raises(ConflictError):
        event_service.create_event(_create_payload())


def test_update_missing_not_found(event_service: CalendarEventService) -> None:
    """Update missing id raises not found."""
    with pytest.raises(NotFoundError):
        event_service.update_event(uuid.uuid4(), EventUpdateRequest(title="X"))