"""Shared pagination query parameters and helpers."""

from __future__ import annotations

import math
from typing import Annotated, Any

from fastapi import Depends, Query
from pydantic import BaseModel, Field, field_validator


class PaginationParams(BaseModel):
    """Validated pagination query parameters."""

    page: int = Field(default=1, ge=1, description="1-based page number.")
    limit: int = Field(default=20, ge=1, le=100, description="Page size (max 100).")

    @field_validator("page", "limit", mode="before")
    @classmethod
    def reject_non_integer(cls, value: Any) -> Any:
        """Reject non-integer pagination values."""
        if value is not None and not isinstance(value, int):
            if isinstance(value, str) and value.isdigit():
                return int(value)
            raise ValueError("Pagination values must be integers")
        return value

    @property
    def offset(self) -> int:
        """Return SQL offset for the current page."""
        return (self.page - 1) * self.limit


def get_pagination_params(
    page: int = Query(1, ge=1, description="1-based page number."),
    limit: int = Query(20, ge=1, le=100, description="Page size (max 100)."),
) -> PaginationParams:
    """FastAPI dependency for validated pagination query parameters."""
    return PaginationParams(page=page, limit=limit)


PaginationDep = Annotated[PaginationParams, Depends(get_pagination_params)]


class PaginationMeta(BaseModel):
    """Pagination metadata included in list responses."""

    total: int = Field(description="Total number of matching records.")
    total_count: int = Field(description="Alias of total for legacy clients.")
    page: int
    limit: int
    total_pages: int
    has_next: bool
    has_previous: bool


def build_pagination_meta(total: int, pagination: PaginationParams) -> PaginationMeta:
    """Build pagination metadata from count and query parameters."""
    total_pages = math.ceil(total / pagination.limit) if total > 0 else 0
    return PaginationMeta(
        total=total,
        total_count=total,
        page=pagination.page,
        limit=pagination.limit,
        total_pages=total_pages,
        has_next=pagination.page < total_pages if total > 0 else False,
        has_previous=pagination.page > 1 and total > 0,
    )