"""Category management business logic."""

import uuid

from app.exceptions.domain import ConflictError, NotFoundError
from app.models.category import Category
from app.repositories.category_repository import CategoryRepository
from app.schemas.category import CategoryCreateRequest, CategoryUpdateRequest
from app.schemas.pagination import PaginationParams
from app.services.audit_log_service import AuditLogService, audit_scope


class CategoryService:
    """Use cases for marketing categories."""

    def __init__(
        self,
        category_repository: CategoryRepository,
        audit_log_service: AuditLogService | None = None,
    ) -> None:
        self._categories = category_repository
        self._audit = audit_log_service

    def create_category(
        self,
        payload: CategoryCreateRequest,
        *,
        actor_user_id: uuid.UUID | None = None,
    ) -> Category:
        """Create a category after uniqueness checks."""
        with audit_scope(
            self._audit,
            user_id=actor_user_id,
            action=f"Created category {payload.category_name}",
            action_type="Create",
        ) as audit:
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
            audit.stage()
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

    def update_category(
        self,
        category_id: uuid.UUID,
        payload: CategoryUpdateRequest,
        *,
        actor_user_id: uuid.UUID | None = None,
    ) -> Category:
        """Update category fields after validation."""
        with audit_scope(
            self._audit,
            user_id=actor_user_id,
            action=f"Updated category {payload.category_name}",
            action_type="Update",
        ) as audit:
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
            audit.stage()
            return self._categories.save(category)

    def delete_category(
        self,
        category_id: uuid.UUID,
        *,
        actor_user_id: uuid.UUID | None = None,
    ) -> None:
        """Soft-delete a category."""
        with audit_scope(
            self._audit,
            user_id=actor_user_id,
            action=f"Deleted category {category_id}",
            action_type="Delete",
        ) as audit:
            category = self._categories.get_by_id(category_id)
            if category is None:
                raise NotFoundError("Category not found.", code="CATEGORY_NOT_FOUND")
            audit.stage(f"Deleted category {category.category_name}")
            self._categories.soft_delete(category)