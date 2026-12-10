"""Marketing category business logic."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.exceptions.domain import ConflictError, NotFoundError
from app.models.marketing_category import MarketingCategory
from app.repositories.marketing_category_repository import MarketingCategoryRepository
from app.schemas.marketing_category import (
    CategoryCreateRequest,
    CategoryListData,
    CategoryResponse,
    CategoryUpdateRequest,
)
from app.schemas.pagination import PaginationParams, build_pagination_meta
from app.utils.datetime_parse import format_iso8601_z


class MarketingCategoryService:
    """CRUD for marketing categories."""

    def __init__(self, repository: MarketingCategoryRepository) -> None:
        self._repository = repository

    @classmethod
    def from_session(cls, db: Session) -> MarketingCategoryService:
        return cls(MarketingCategoryRepository(db))

    def _to_response(self, category: MarketingCategory) -> CategoryResponse:
        status = "active" if category.is_active else "inactive"
        return CategoryResponse(
            id=category.id,
            category_name=category.category_name,
            description=category.description,
            created_date=format_iso8601_z(category.created_at),
            status=status,
            title=category.category_name,
            name=category.category_name,
        )

    def list_categories(
        self,
        *,
        search: str | None,
        pagination: PaginationParams,
    ) -> CategoryListData:
        rows, total = self._repository.list_paginated(
            search=search,
            offset=pagination.offset,
            limit=pagination.limit,
        )
        meta = build_pagination_meta(total, pagination)
        return CategoryListData.build([self._to_response(row) for row in rows], meta)

    def create(self, payload: CategoryCreateRequest) -> CategoryResponse:
        if self._repository.exists_by_name(payload.category_name):
            raise ConflictError(
                "A category with this name already exists.",
                code="CATEGORY_NAME_ALREADY_EXISTS",
            )
        entity = MarketingCategory(
            category_name=payload.category_name,
            description=payload.description,
            is_active=True,
        )
        saved = self._repository.create(entity)
        return self._to_response(saved)

    def update(self, category_id: uuid.UUID, payload: CategoryUpdateRequest) -> CategoryResponse:
        category = self._repository.get_active_by_id(category_id)
        if category is None:
            raise NotFoundError("Category not found.")

        if self._repository.exists_by_name(payload.category_name, exclude_id=category.id):
            raise ConflictError(
                "A category with this name already exists.",
                code="CATEGORY_NAME_ALREADY_EXISTS",
            )

        category.category_name = payload.category_name
        category.description = payload.description
        refreshed = self._repository.refresh(category)
        return self._to_response(refreshed)

    def delete(self, category_id: uuid.UUID) -> None:
        category = self._repository.get_active_by_id(category_id)
        if category is None:
            raise NotFoundError("Category not found.")
        self._repository.soft_delete(category)