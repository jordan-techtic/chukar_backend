"""Unit tests for marketing calendar filter service."""

import uuid

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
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

    outcome = service.apply_filters(
        user_id=user_id,
        payload=CalendarFilterApplyRequest(
            activity_categories=[str(category.id)],
            activity_types=[str(activity_type.id)],
            email="user@example.com",
        ),
    )
    assert outcome.preset.id
    assert outcome.created is True
    assert outcome.results.total_count >= 0


def test_apply_filters_is_idempotent_and_ignores_pagination(
    filter_service: tuple[MarketingCalendarFilterService, Session, uuid.UUID],
) -> None:
    """Re-applying the same preset (any page) reuses it instead of raising 409."""
    service, session, user_id = filter_service
    category = session.scalars(select(Category)).one()
    activity_type = session.scalars(select(ActivityType)).one()
    payload = CalendarFilterApplyRequest(
        activity_categories=[str(category.id)],
        activity_types=[str(activity_type.id)],
        email="dup@example.com",
    )
    first = service.apply_filters(user_id=user_id, payload=payload)
    again = service.apply_filters(user_id=user_id, payload=payload)
    page_two = service.apply_filters(
        user_id=user_id,
        payload=payload.model_copy(update={"page": 2, "limit": 5}),
    )
    assert first.created is True
    assert again.created is False
    assert page_two.created is False
    assert again.preset.id == first.preset.id == page_two.preset.id
    assert page_two.results.page == 2


def test_apply_filters_duplicate_ids_in_one_request_conflict(
    filter_service: tuple[MarketingCalendarFilterService, Session, uuid.UUID],
) -> None:
    """The same id twice in one body is duplicate criteria (409)."""
    service, session, user_id = filter_service
    category = session.scalars(select(Category)).one()
    activity_type = session.scalars(select(ActivityType)).one()
    with pytest.raises(ConflictError) as exc:
        service.apply_filters(
            user_id=user_id,
            payload=CalendarFilterApplyRequest(
                activity_categories=[str(category.id), str(category.id)],
                activity_types=[str(activity_type.id)],
                email="dup@example.com",
            ),
        )
    assert exc.value.code == "DUPLICATE_FILTER_CRITERIA"


def test_type_without_category_does_not_match_everything(
    filter_service: tuple[MarketingCalendarFilterService, Session, uuid.UUID],
) -> None:
    """Regression: a type with category NULL used to pass any category filter."""
    service, session, user_id = filter_service
    category = session.scalars(select(Category)).one()
    orphan = ActivityType(activity_name="Orphan type", color="#000000", category=None)
    session.add(orphan)
    session.commit()
    with pytest.raises(BadRequestError) as exc:
        service.apply_filters(
            user_id=user_id,
            payload=CalendarFilterApplyRequest(
                activity_categories=[str(category.id)],
                activity_types=[str(orphan.id)],
                email="user@example.com",
            ),
        )
    assert exc.value.code == "FILTER_TYPE_CATEGORY_MISMATCH"
    assert str(orphan.id) in (exc.value.fields or {})


def test_partial_category_mismatch_is_rejected_not_dropped(
    filter_service: tuple[MarketingCalendarFilterService, Session, uuid.UUID],
) -> None:
    """Regression: a mismatched type alongside a matching one used to be silently dropped."""
    service, session, user_id = filter_service
    category = session.scalars(select(Category)).one()
    matching = session.scalars(select(ActivityType)).one()
    other = ActivityType(activity_name="Print ad", color="#000000", category="Print")
    session.add(other)
    session.commit()
    with pytest.raises(BadRequestError) as exc:
        service.apply_filters(
            user_id=user_id,
            payload=CalendarFilterApplyRequest(
                activity_categories=[str(category.id)],
                activity_types=[str(matching.id), str(other.id)],
                email="user@example.com",
            ),
        )
    assert exc.value.code == "FILTER_TYPE_CATEGORY_MISMATCH"
    assert list((exc.value.fields or {}).keys()) == [str(other.id)]


def test_category_match_is_case_insensitive(
    filter_service: tuple[MarketingCalendarFilterService, Session, uuid.UUID],
) -> None:
    """Type.category is free text; matching ignores case/whitespace."""
    service, session, user_id = filter_service
    category = session.scalars(select(Category)).one()
    loose = ActivityType(activity_name="MMS send", color="#000000", category=" promotions ")
    session.add(loose)
    session.commit()
    outcome = service.apply_filters(
        user_id=user_id,
        payload=CalendarFilterApplyRequest(
            activity_categories=[str(category.id)],
            activity_types=[str(loose.id)],
            email="user@example.com",
        ),
    )
    assert outcome.created is True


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