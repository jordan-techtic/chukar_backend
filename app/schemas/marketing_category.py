"""Marketing category API schemas."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.schemas.pagination import PaginationMeta


class CategoryCreateRequest(BaseModel):
    """Create category payload."""

    model_config = {
        "json_schema_extra": {
            "example": {
                "category_name": "Email Campaigns",
                "description": "Campaigns for email marketing",
            }
        }
    }

    category_name: str = Field(..., min_length=1, max_length=100, description="Unique category name.")
    description: str | None = Field(default=None, max_length=255, description="Optional description.")

    @field_validator("category_name", "description", mode="before")
    @classmethod
    def trim_strings(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("description", mode="before")
    @classmethod
    def empty_description_to_none(cls, value: Any) -> Any:
        if isinstance(value, str) and not value.strip():
            return None
        return value


class CategoryUpdateRequest(BaseModel):
    """Update category payload (full replace of name and description)."""

    category_name: str = Field(..., min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=255)

    @field_validator("category_name", "description", mode="before")
    @classmethod
    def trim_strings(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value


class CategoryResponse(BaseModel):
    """Category row for manage-category table."""

    id: uuid.UUID
    category_name: str
    description: str | None = None
    created_date: str = Field(description="ISO 8601 UTC created timestamp.")
    status: str = Field(description="active or inactive.")
    title: str = Field(description="UI alias of category_name.")
    name: str = Field(description="UI alias of category_name.")
    email: str | None = None
    link: str | None = None
    address: str | None = None


class CategoryListData(BaseModel):
    categories: list[CategoryResponse]
    items: list[CategoryResponse]
    total: int
    total_count: int
    page: int
    limit: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def build(cls, categories: list[CategoryResponse], meta: PaginationMeta) -> CategoryListData:
        return cls(
            categories=categories,
            items=categories,
            total=meta.total,
            total_count=meta.total_count,
            page=meta.page,
            limit=meta.limit,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_previous=meta.has_previous,
        )


class CategoryCreateSuccessResponse(BaseModel):
    success: bool = True
    message: str = "Category created successfully."
    data: CategoryResponse


class CategoryUpdateSuccessResponse(BaseModel):
    success: bool = True
    message: str = "Category updated successfully."
    data: CategoryResponse


class CategoryListSuccessResponse(BaseModel):
    success: bool = True
    message: str = "Categories retrieved successfully."
    data: CategoryListData