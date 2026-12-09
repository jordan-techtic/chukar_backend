"""Category creation business logic."""

from app.exceptions.domain import ConflictError
from app.models.category import Category
from app.repositories.category_repository import CategoryRepository
from app.schemas.category import CategoryCreateRequest


class CategoryService:
    """Use cases for marketing categories."""

    def __init__(self, category_repository: CategoryRepository) -> None:
        self._categories = category_repository

    def create_category(self, payload: CategoryCreateRequest) -> Category:
        """Create a category after uniqueness checks."""
        if self._categories.get_by_name(payload.category_name):
            raise ConflictError(
                "A category with this name already exists.",
                code="CATEGORY_NAME_EXISTS",
            )

        category = Category(
            category_name=payload.category_name,
            description=payload.description,
            is_active=True,
        )
        return self._categories.create(category)