"""Unit tests for holiday service."""

from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.exceptions.domain import BadRequestError, ConflictError, NotFoundError
from app.models.holiday import Holiday
from app.repositories.holiday_repository import HolidayRepository
from app.schemas.holiday import HolidayCreateRequest
from app.schemas.pagination import PaginationParams
from app.services.holiday_service import HolidayService


@pytest.fixture
def holiday_service() -> tuple[HolidayService, Session]:
    """Service backed by in-memory SQLite."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = session_factory()
    service = HolidayService(HolidayRepository(session))
    yield service, session
    session.close()
    Base.metadata.drop_all(engine)


def test_create_holiday_success(holiday_service: tuple[HolidayService, Session]) -> None:
    """Valid payload creates a holiday."""
    service, _session = holiday_service
    payload = HolidayCreateRequest(
        holiday_name="Thanksgiving Day",
        start_date="2026-11-25",
        end_date="2026-11-25",
    )
    holiday = service.create_holiday(payload)
    assert holiday.holiday_name == "Thanksgiving Day"


def test_create_duplicate_name(holiday_service: tuple[HolidayService, Session]) -> None:
    """Duplicate holiday name raises conflict."""
    service, session = holiday_service
    session.add(
        Holiday(
            holiday_name="Labor Day",
            start_date=date(2026, 9, 7),
            end_date=date(2026, 9, 7),
            is_active=True,
        )
    )
    session.commit()

    payload = HolidayCreateRequest(
        holiday_name="Labor Day",
        start_date="2026-09-07",
        end_date="2026-09-07",
    )
    with pytest.raises(ConflictError) as exc:
        service.create_holiday(payload)
    assert exc.value.code == "HOLIDAY_NAME_EXISTS"


def test_invalid_date_range(holiday_service: tuple[HolidayService, Session]) -> None:
    """End before start raises bad request."""
    service, _session = holiday_service
    payload = HolidayCreateRequest(
        holiday_name="Bad Range",
        start_date="2026-12-01",
        end_date="2026-11-01",
    )
    with pytest.raises(BadRequestError) as exc:
        service.create_holiday(payload)
    assert exc.value.code == "INVALID_DATE_RANGE"


def test_get_holiday_not_found(holiday_service: tuple[HolidayService, Session]) -> None:
    """Missing id raises not found."""
    service, _session = holiday_service
    import uuid

    with pytest.raises(NotFoundError) as exc:
        service.get_holiday(uuid.uuid4())
    assert exc.value.code == "HOLIDAY_NOT_FOUND"


def test_list_holidays_paginated(holiday_service: tuple[HolidayService, Session]) -> None:
    """List returns total for pagination."""
    service, session = holiday_service
    session.add(
        Holiday(
            holiday_name="New Year's Day",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 1),
            is_active=True,
        )
    )
    session.commit()

    rows, total = service.list_holidays(search=None, pagination=PaginationParams(page=1, limit=20))
    assert total == 1
    assert len(rows) == 1