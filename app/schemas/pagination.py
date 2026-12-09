"""Shared pagination query parameters and helpers."""

import math

from pydantic import BaseModel, Field, field_validator


class PaginationParams(BaseModel):
    """Validated pagination query parameters."""

    page: int = Field(default=1, ge=1, description="1-based page number.")
    limit: int = Field(default=20, ge=1, le=100, description="Page size (max 100).")

    @field_validator("page", "limit", mode="before")
    @classmethod
    def reject_invalid_numeric(cls, value: object) -> object:
        """Reject non-integer pagination values."""
        if isinstance(value, bool):
            raise ValueError("Pagination values must be integers.")
        return value

    @property
    def offset(self) -> int:
        """Return SQL offset for the current page."""
        return (self.page - 1) * self.limit


class PaginationMeta(BaseModel):
    """Pagination metadata included in list responses."""

    total: int = Field(..., description="Total number of matching records.")
    total_count: int = Field(..., description="Alias of total for legacy clients.")
    page: int
    limit: int
    total_pages: int
    has_next: bool
    has_previous: bool


def build_pagination_meta(total: int, page: int, limit: int) -> PaginationMeta:
    """Build pagination metadata from count and query parameters."""
    total_pages = math.ceil(total / limit) if total > 0 else 0
    return PaginationMeta(
        total=total,
        total_count=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_previous=page > 1 and total > 0,
    )