"""Category management business logic."""

import uuid

from app.exceptions.domain import ConflictError, NotFoundError
from app.models.category import Category
from app.repositories.category_repository import CategoryRepository
from app.schemas.category import CategoryCreateRequest, CategoryUpdateRequest
from app.schemas.pagination import PaginationParams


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

    def list_categories(
        self,
        *,
        search: str | None,
        pagination: PaginationParams,
    ) -> tuple[list[Category], int]:
        """List active categories with optional search."""
        return self._categories.list_active(
            search=search,
            offset=pagination.offset,
            limit=pagination.limit,
        )

    def update_category(self, category_id: uuid.UUID, payload: CategoryUpdateRequest) -> Category:
        """Update category fields after validation."""
        category = self._categories.get_by_id(category_id)
        if category is None:
            raise NotFoundError("Category not found.", code="CATEGORY_NOT_FOUND")

        if payload.category_name != category.category_name:
            if self._categories.get_by_name(payload.category_name, exclude_id=category_id):
                raise ConflictError(
                    "A category with this name already exists.",
                    code="CATEGORY_NAME_EXISTS",
                )

        category.category_name = payload.category_name
        category.description = payload.description
        return self._categories.save(category)

    def delete_category(self, category_id: uuid.UUID) -> None:
        """Soft-delete a category."""
        category = self._categories.get_by_id(category_id)
        if category is None:
            raise NotFoundError("Category not found.", code="CATEGORY_NOT_FOUND")
        self._categories.soft_delete(category)