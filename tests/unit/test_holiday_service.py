"""Unit tests for HolidayService."""

import uuid
from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.exceptions.domain import ConflictError, NotFoundError
from app.models.holiday import Holiday
from app.repositories.holiday_repository import HolidayRepository
from app.schemas.holiday import HolidayCreateRequest
from app.schemas.pagination import PaginationParams
from app.services.holiday_service import HolidayService


@pytest.fixture
def holiday_service() -> HolidayService:
    """Service backed by in-memory sqlite."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    return HolidayService(HolidayRepository(session))


def test_create_duplicate_name_raises(holiday_service: HolidayService) -> None:
    """Duplicate names raise conflict."""
    payload = HolidayCreateRequest(
        holiday_name="Labor Day",
        start_date=date(2026, 9, 7),
        end_date=date(2026, 9, 7),
    )
    holiday_service.create_holiday(payload)
    with pytest.raises(ConflictError):
        holiday_service.create_holiday(payload)


def test_get_missing_holiday_raises(holiday_service: HolidayService) -> None:
    """Missing id raises not found."""
    with pytest.raises(NotFoundError):
        holiday_service.get_holiday(uuid.uuid4())


def test_list_returns_empty_page(holiday_service: HolidayService) -> None:
    """Empty table still returns pagination metadata."""
    result = holiday_service.list_holidays(search=None, pagination=PaginationParams(page=1, limit=20))
    assert result.holidays == []
    assert result.total_count == 0
    assert result.has_next is False