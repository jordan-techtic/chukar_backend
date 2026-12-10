"""Unit tests for marketing activity service."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.db.base import Base
from app.exceptions.domain import BadRequestError, ConflictError, NotFoundError
from app.schemas.marketing_activity import MarketingActivityCreateRequest, MarketingActivityUpdateRequest
from app.schemas.pagination import PaginationParams
from app.services.marketing_activity_service import MarketingActivityService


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


def test_create_list_update_delete(db_session: Session) -> None:
    service = MarketingActivityService.from_session(db_session)
    created = service.create(
        MarketingActivityCreateRequest(
            activity_name="SMS Blast",
            activity_type="SMS send",
            notes="Monthly SMS",
        )
    )
    db_session.commit()
    listed = service.list_activities(
        search="SMS",
        sort="activity_name",
        pagination=PaginationParams(page=1, limit=20),
    )
    assert listed.total_count == 1
    assert listed.activities[0].status == "active"

    updated = service.update(
        created.id,
        MarketingActivityUpdateRequest(
            activity_name="SMS Blast Updated",
            activity_type="SMS send",
            notes="Updated",
        ),
    )
    assert updated.activity_name == "SMS Blast Updated"

    service.delete(created.id)
    db_session.commit()
    with pytest.raises(NotFoundError):
        service.update(
            created.id,
            MarketingActivityUpdateRequest(
                activity_name="X",
                activity_type="Blog post",
            ),
        )


def test_duplicate_name_conflict(db_session: Session) -> None:
    service = MarketingActivityService.from_session(db_session)
    payload = MarketingActivityCreateRequest(
        activity_name="Unique Activity",
        activity_type="Blog post",
    )
    service.create(payload)
    with pytest.raises(ConflictError):
        service.create(payload)


def test_email_send_requires_email(db_session: Session) -> None:
    service = MarketingActivityService.from_session(db_session)
    with pytest.raises(BadRequestError):
        service.create(
            MarketingActivityCreateRequest(
                activity_name="Email Activity",
                activity_type="Email send",
            )
        )