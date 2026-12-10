"""Unit tests for company holiday service."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.db.base import Base
from app.exceptions.domain import ConflictError, NotFoundError
from app.schemas.company_holiday import HolidayCreateRequest, HolidayUpdateRequest
from app.schemas.pagination import PaginationParams
from app.services.company_holiday_service import CompanyHolidayService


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


def test_create_list_update_holiday(db_session: Session) -> None:
    service = CompanyHolidayService.from_session(db_session)
    created = service.create(
        HolidayCreateRequest(
            holiday_name="New Year's Day",
            start_date="2026-01-01",
            end_date="2026-01-01",
        )
    )
    db_session.commit()
    listed = service.list_holidays(search="Year", pagination=PaginationParams(page=1, limit=20))
    assert listed.total_count == 1
    assert listed.holidays[0].status == "active"

    updated = service.update(created.id, HolidayUpdateRequest(holiday_name="New Year"))
    assert updated.holiday_name == "New Year"


def test_duplicate_name_conflict(db_session: Session) -> None:
    service = CompanyHolidayService.from_session(db_session)
    payload = HolidayCreateRequest(
        holiday_name="Christmas Day",
        start_date="2026-12-25",
        end_date="2026-12-25",
    )
    service.create(payload)
    with pytest.raises(ConflictError):
        service.create(payload)


def test_update_missing_not_found(db_session: Session) -> None:
    service = CompanyHolidayService.from_session(db_session)
    with pytest.raises(NotFoundError):
        service.update(uuid.uuid4(), HolidayUpdateRequest(holiday_name="Ghost"))