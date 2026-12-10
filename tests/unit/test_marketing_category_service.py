"""Unit tests for marketing category service."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.db.base import Base
from app.exceptions.domain import ConflictError, NotFoundError
from app.schemas.marketing_category import CategoryCreateRequest, CategoryUpdateRequest
from app.schemas.pagination import PaginationParams
from app.services.marketing_category_service import MarketingCategoryService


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


def test_crud_category(db_session: Session) -> None:
    service = MarketingCategoryService.from_session(db_session)
    created = service.create(
        CategoryCreateRequest(category_name="Product Focus", description="Seasonal SKUs")
    )
    db_session.commit()

    listed = service.list_categories(search="Product", pagination=PaginationParams())
    assert listed.total_count == 1

    updated = service.update(
        created.id,
        CategoryUpdateRequest(category_name="Product Campaigns", description=None),
    )
    assert updated.category_name == "Product Campaigns"

    service.delete(created.id)
    db_session.commit()
    with pytest.raises(NotFoundError):
        service.update(created.id, CategoryUpdateRequest(category_name="X"))


def test_duplicate_raises_conflict(db_session: Session) -> None:
    service = MarketingCategoryService.from_session(db_session)
    payload = CategoryCreateRequest(category_name="Promotions")
    service.create(payload)
    with pytest.raises(ConflictError):
        service.create(payload)