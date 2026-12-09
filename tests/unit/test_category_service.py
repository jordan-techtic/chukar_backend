"""Unit tests for CategoryService."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.exceptions.domain import ConflictError
from app.repositories.category_repository import CategoryRepository
from app.schemas.category import CategoryCreateRequest
from app.services.category_service import CategoryService


@pytest.fixture
def category_service() -> CategoryService:
    """Service backed by in-memory sqlite."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    return CategoryService(CategoryRepository(session))


def test_create_category_success(category_service: CategoryService) -> None:
    """Valid payload returns serialized category."""
    result = category_service.create_category(
        CategoryCreateRequest(category_name="Events", description="Live events"),
    )
    assert result.category_name == "Events"
    assert result.name == "Events"
    assert result.description == "Live events"


def test_create_duplicate_raises_conflict(category_service: CategoryService) -> None:
    """Duplicate names raise conflict."""
    payload = CategoryCreateRequest(category_name="SMS")
    category_service.create_category(payload)
    with pytest.raises(ConflictError) as exc_info:
        category_service.create_category(payload)
    assert exc_info.value.code == "CATEGORY_NAME_ALREADY_EXISTS"