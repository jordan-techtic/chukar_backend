"""Unit tests for category service."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.exceptions.domain import ConflictError
from app.models.category import Category
from app.repositories.category_repository import CategoryRepository
from app.schemas.category import CategoryCreateRequest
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