"""Category business logic."""

from app.exceptions.domain import ConflictError
from app.models.category import Category
from app.repositories.category_repository import CategoryRepository
from app.schemas.category import CategoryCreateRequest, CategoryResponse


class CategoryService:
    """Create and manage marketing activity categories."""

    def __init__(self, repository: CategoryRepository) -> None:
        self._repository = repository

    @staticmethod
    def _serialize(category: Category) -> CategoryResponse:
        """Map ORM category to API response."""
        return CategoryResponse.from_values(
            category_id=str(category.id),
            category_name=category.category_name,
            description=category.description,
        )

    def create_category(self, payload: CategoryCreateRequest) -> CategoryResponse:
        """
        Create a category with a unique name.

        Raises:
            ConflictError: When category_name is already used.
        """
        normalized_name = payload.category_name
        if self._repository.exists_by_name(normalized_name):
            raise ConflictError(
                message="A category with this name already exists.",
                code="CATEGORY_NAME_ALREADY_EXISTS",
            )
        category = Category(category_name=normalized_name, description=payload.description)
        created = self._repository.create(category)
        return self._serialize(created)