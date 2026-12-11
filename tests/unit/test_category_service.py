"""Unit tests for category service."""

import uuid

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.exceptions.domain import ConflictError, NotFoundError
from app.models.category import Category
from app.repositories.category_repository import CategoryRepository
from app.schemas.category import CategoryCreateRequest, CategoryUpdateRequest
from app.schemas.pagination import PaginationParams
from app.services.category_service import CategoryService


@pytest.fixture
def category_service() -> tuple[CategoryService, Session]:
    """Service backed by in-memory SQLite."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = session_factory()
    service = CategoryService(CategoryRepository(session))
    yield service, session
    session.close()
    Base.metadata.drop_all(engine)


def test_create_category_success(category_service: tuple[CategoryService, Session]) -> None:
    """Valid payload creates a category."""
    service, _session = category_service
    payload = CategoryCreateRequest(
        category_name="Promotions",
        description="Promotional sends",
    )
    category = service.create_category(payload)
    assert category.category_name == "Promotions"
    assert category.description == "Promotional sends"


def test_create_category_duplicate(category_service: tuple[CategoryService, Session]) -> None:
    """Duplicate name raises conflict."""
    service, session = category_service
    session.add(Category(category_name="Email", description=None, is_active=True))
    session.commit()

    payload = CategoryCreateRequest(category_name="Email", description="dup")
    with pytest.raises(ConflictError) as exc:
        service.create_category(payload)
    assert exc.value.code == "CATEGORY_NAME_EXISTS"


def test_list_categories_paginated(category_service: tuple[CategoryService, Session]) -> None:
    """List returns active categories only."""
    service, session = category_service
    session.add(
        Category(category_name="Blog posts", description="Content", is_active=True),
    )
    session.commit()
    rows, total = service.list_categories(
        search=None,
        pagination=PaginationParams(page=1, limit=20),
    )
    assert total == 1
    assert rows[0].category_name == "Blog posts"


def test_update_category_success(category_service: tuple[CategoryService, Session]) -> None:
    """Update applies name and description."""
    service, session = category_service
    category = Category(category_name="Promotions", description="Old", is_active=True)
    session.add(category)
    session.commit()
    updated = service.update_category(
        category.id,
        CategoryUpdateRequest(
            category_name="Promotions Updated",
            description="New desc",
        ),
    )
    assert updated.category_name == "Promotions Updated"
    assert updated.description == "New desc"


def test_update_category_not_found(category_service: tuple[CategoryService, Session]) -> None:
    """Update missing category raises not found."""
    service, _session = category_service
    with pytest.raises(NotFoundError) as exc:
        service.update_category(
            uuid.uuid4(),
            CategoryUpdateRequest(category_name="Ghost", description=None),
        )
    assert exc.value.code == "CATEGORY_NOT_FOUND"


def test_update_category_duplicate_name(category_service: tuple[CategoryService, Session]) -> None:
    """Renaming to existing name raises conflict."""
    service, session = category_service
    session.add_all(
        [
            Category(category_name="Email", description=None, is_active=True),
            Category(category_name="SMS", description=None, is_active=True),
        ]
    )
    session.commit()
    sms = session.scalars(select(Category).where(Category.category_name == "SMS")).first()
    assert sms is not None
    with pytest.raises(ConflictError) as exc:
        service.update_category(
            sms.id,
            CategoryUpdateRequest(category_name="Email", description=None),
        )
    assert exc.value.code == "CATEGORY_NAME_EXISTS"


def test_delete_category_soft(category_service: tuple[CategoryService, Session]) -> None:
    """Delete marks category inactive."""
    service, session = category_service
    category = Category(category_name="Temp", description=None, is_active=True)
    session.add(category)
    session.commit()
    service.delete_category(category.id)
    stored = session.get(Category, category.id)
    assert stored is not None
    assert stored.is_active is False