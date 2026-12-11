"""Unit tests for marketing calendar filter service."""

import uuid

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.exceptions.domain import BadRequestError, ConflictError
from app.models.activity_type import ActivityType
from app.models.category import Category
from app.models.user import User, UserRole
from app.repositories.activity_repository import ActivityRepository
from app.repositories.activity_type_repository import ActivityTypeRepository
from app.repositories.category_repository import CategoryRepository
from app.repositories.marketing_calendar_filter_repository import (
    MarketingCalendarFilterRepository,
)
from app.schemas.marketing_calendar_filter import CalendarFilterApplyRequest
from app.services.marketing_calendar_filter_service import MarketingCalendarFilterService
from app.core.security import hash_password


@pytest.fixture
def filter_service() -> tuple[MarketingCalendarFilterService, Session, uuid.UUID]:
    """Service with in-memory database and seeded category/type."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = session_factory()

    user = User(
        email="filter@test.com",
        first_name="Filter",
        last_name="User",
        hashed_password=hash_password("Password123!"),
        role=UserRole.MARKETING_TEAM_MEMBER.value,
        management_role="User",
        is_active=True,
    )
    session.add(user)
    category = Category(category_name="Promotions", description="Promo")
    session.add(category)
    session.flush()
    activity_type = ActivityType(
        activity_name="SMS send",
        color="#112233",
        category=category.category_name,
        is_active=True,
    )
    session.add(activity_type)
    session.commit()

    service = MarketingCalendarFilterService(
        CategoryRepository(session),
        ActivityTypeRepository(session),
        ActivityRepository(session),
        MarketingCalendarFilterRepository(session),
    )
    yield service, session, user.id
    session.close()
    Base.metadata.drop_all(engine)


def test_apply_filters_success(
    filter_service: tuple[MarketingCalendarFilterService, Session, uuid.UUID],
) -> None:
    """Valid filter creates preset and returns list data."""
    service, session, user_id = filter_service
    category = session.scalars(select(Category)).one()
    activity_type = session.scalars(select(ActivityType)).one()

    preset, results = service.apply_filters(
        user_id=user_id,
        payload=CalendarFilterApplyRequest(
            activity_categories=[str(category.id)],
            activity_types=[str(activity_type.id)],
            email="user@example.com",
        ),
    )
    assert preset.id
    assert results.total_count >= 0


def test_apply_filters_duplicate_raises_conflict(
    filter_service: tuple[MarketingCalendarFilterService, Session, uuid.UUID],
) -> None:
    """Second identical apply raises conflict."""
    service, session, user_id = filter_service
    category = session.scalars(select(Category)).one()
    activity_type = session.scalars(select(ActivityType)).one()
    payload = CalendarFilterApplyRequest(
        activity_categories=[str(category.id)],
        activity_types=[str(activity_type.id)],
        email="dup@example.com",
    )
    service.apply_filters(user_id=user_id, payload=payload)
    with pytest.raises(ConflictError) as exc:
        service.apply_filters(user_id=user_id, payload=payload)
    assert exc.value.code == "FILTER_ALREADY_EXISTS"


def test_apply_filters_invalid_category_raises_bad_request(
    filter_service: tuple[MarketingCalendarFilterService, Session, uuid.UUID],
) -> None:
    """Unknown category id raises bad request."""
    service, session, user_id = filter_service
    activity_type = session.scalars(select(ActivityType)).one()
    with pytest.raises(BadRequestError) as exc:
        service.apply_filters(
            user_id=user_id,
            payload=CalendarFilterApplyRequest(
                activity_categories=[str(uuid.uuid4())],
                activity_types=[str(activity_type.id)],
                email="user@example.com",
            ),
        )
    assert exc.value.code == "INVALID_FILTER_CATEGORY_ID"