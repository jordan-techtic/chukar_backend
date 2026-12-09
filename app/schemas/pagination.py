"""Shared pagination query parameters and list metadata."""

import math
from typing import Self

from pydantic import BaseModel, Field


class PaginationParams(BaseModel):
    """Validated page/limit query parameters."""

    page: int = Field(default=1, ge=1, description="Page number (1-based).")
    limit: int = Field(default=20, ge=1, le=100, description="Page size (max 100).")

    @property
    def offset(self) -> int:
        """SQL offset for the current page."""
        return (self.page - 1) * self.limit


class PageMeta(BaseModel):
    """Pagination metadata returned with collection responses."""

    page: int
    limit: int
    total: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def from_total(cls, *, total: int, page: int, limit: int) -> Self:
        """Build metadata from total row count."""
        total_pages = math.ceil(total / limit) if total > 0 else 0
        return cls(
            page=page,
            limit=limit,
            total=total,
            total_pages=total_pages,
            has_next=page < total_pages if total_pages else False,
            has_previous=page > 1 and total > 0,
        )