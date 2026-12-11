"""Unit tests for calendar event service."""

import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.exceptions.domain import ConflictError, NotFoundError
from app.models.calendar_event import CalendarEvent
from app.repositories.calendar_event_repository import CalendarEventRepository
from app.schemas.calendar_event import EventCreateRequest, EventListQuery, EventUpdateRequest
from app.services.calendar_event_service import CalendarEventService


@pytest.fixture
def event_service() -> tuple[CalendarEventService, Session]:
    """Service backed by in-memory SQLite."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = session_factory()
    service = CalendarEventService(CalendarEventRepository(session))
    yield service, session
    session.close()
    Base.metadata.drop_all(engine)


def _create_payload(**overrides: object) -> EventCreateRequest:
    data = {
        "title": "Great Prosser Balloon Rally",
        "start_date": "2023-09-01T00:00:00Z",
        "end_date": "2023-09-01T23:59:59Z",
        "description": "Annual hot air balloon festival",
    }
    data.update(overrides)
    return EventCreateRequest(**data)


def test_create_event_success(event_service: tuple[CalendarEventService, Session]) -> None:
    """Valid payload creates an event."""
    service, _session = event_service
    event = service.create_event(_create_payload(), created_by_id=None)
    assert event.title == "Great Prosser Balloon Rally"
    assert event.description == "Annual hot air balloon festival"


def test_create_event_duplicate_title(event_service: tuple[CalendarEventService, Session]) -> None:
    """Duplicate title raises conflict."""
    service, session = event_service
    session.add(
        CalendarEvent(
            title="Budget Reallocation",
            start_date=datetime(2023, 9, 1, tzinfo=UTC),
            end_date=datetime(2023, 9, 1, 12, 0, tzinfo=UTC),
            description=None,
            is_active=True,
        )
    )
    session.commit()

    with pytest.raises(ConflictError) as exc:
        service.create_event(
            _create_payload(title="Budget Reallocation"),
            created_by_id=None,
        )
    assert exc.value.code == "EVENT_TITLE_EXISTS"


def test_list_events_date_filter(event_service: tuple[CalendarEventService, Session]) -> None:
    """List returns events overlapping the filter window."""
    service, session = event_service
    session.add_all(
        [
            CalendarEvent(
                title="In range",
                start_date=datetime(2023, 9, 3, tzinfo=UTC),
                end_date=datetime(2023, 9, 3, 23, 0, tzinfo=UTC),
                is_active=True,
            ),
            CalendarEvent(
                title="Out of range",
                start_date=datetime(2023, 10, 1, tzinfo=UTC),
                end_date=datetime(2023, 10, 1, 23, 0, tzinfo=UTC),
                is_active=True,
            ),
        ]
    )
    session.commit()

    query = EventListQuery(
        start_date="2023-09-01T00:00:00Z",
        end_date="2023-09-07T23:59:59Z",
        page=1,
        limit=20,
    )
    rows, total = service.list_events(query)
    assert total == 1
    assert rows[0].title == "In range"


def test_update_event_not_found(event_service: tuple[CalendarEventService, Session]) -> None:
    """Missing event raises not found."""
    service, _session = event_service

    with pytest.raises(NotFoundError) as exc:
        service.update_event(uuid.uuid4(), EventUpdateRequest(title="New"))
    assert exc.value.code == "EVENT_NOT_FOUND"


def test_delete_event_soft(event_service: tuple[CalendarEventService, Session]) -> None:
    """Delete marks event inactive."""
    service, session = event_service
    event = service.create_event(_create_payload(), created_by_id=None)
    service.delete_event(event.id)
    stored = session.get(CalendarEvent, event.id)
    assert stored is not None
    assert stored.is_active is False