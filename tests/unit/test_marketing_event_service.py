"""Unit tests for marketing event service."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.db.base import Base
from app.exceptions.domain import ConflictError, NotFoundError
from app.schemas.marketing_event import (
    MarketingEventCreateRequest,
    MarketingEventUpdateRequest,
)
from app.schemas.pagination import PaginationParams
from app.services.marketing_event_service import MarketingEventService


@pytest.fixture
def db_session() -> Session:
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


def test_create_list_update_delete_event(db_session: Session) -> None:
    service = MarketingEventService.from_session(db_session)
    created = service.create(
        MarketingEventCreateRequest(
            title="Rally",
            start_date="2023-09-01T00:00:00Z",
            end_date="2023-09-30T00:00:00Z",
        )
    )
    db_session.commit()

    listed = service.list_events(search="Rally", sort="start_date", pagination=PaginationParams())
    assert listed.total_count == 1

    updated = service.update(created.id, MarketingEventUpdateRequest(title="Updated Rally"))
    assert updated.title == "Updated Rally"

    service.delete(created.id)
    db_session.commit()
    with pytest.raises(NotFoundError):
        service.update(created.id, MarketingEventUpdateRequest(title="X"))


def test_duplicate_title_date_conflict(db_session: Session) -> None:
    service = MarketingEventService.from_session(db_session)
    payload = MarketingEventCreateRequest(
        title="Dup",
        start_date="2023-09-01T00:00:00Z",
        end_date="2023-09-02T00:00:00Z",
    )
    service.create(payload)
    with pytest.raises(ConflictError):
        service.create(payload)