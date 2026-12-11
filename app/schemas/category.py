"""Category API schemas."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.category import Category
from app.schemas.common import ApiSuccessResponse
from app.schemas.frontend_compat import FrontendUiFields
from app.schemas.pagination import PageMeta
from app.utils.datetime_parse import format_iso_datetime


class CategoryCreateRequest(BaseModel):
    """POST /marketing-team-member/categories body."""

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "examples": [
                {
                    "category_name": "New Category",
                    "description": "This is a new category for marketing activities.",
                }
            ]
        },
    )

    category_name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Unique category name (1–100 characters).",
        examples=["Email Campaigns"],
    )
    description: str | None = Field(
        default=None,
        max_length=255,
        description="Optional category description.",
        examples=["This is a new category for marketing activities."],
    )

    @field_validator("category_name", mode="before")
    @classmethod
    def strip_category_name(cls, value: object) -> object:
        """Trim category name."""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: object) -> object | None:
        """Trim optional description; blank becomes null."""
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value


class CategoryUpdateRequest(BaseModel):
    """PUT /marketing-team-member/categories/{id} body."""

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "examples": [
                {
                    "category_name": "Email Campaigns",
                    "description": "Updated description for email marketing.",
                }
            ]
        },
    )

    category_name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Updated category name (1–100 characters, unique).",
        examples=["Email Campaigns"],
    )
    description: str | None = Field(
        default=None,
        max_length=255,
        description="Optional updated description.",
        examples=["Campaigns for email marketing"],
    )

    @field_validator("category_name", mode="before")
    @classmethod
    def strip_category_name(cls, value: object) -> object:
        """Trim category name."""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: object) -> object | None:
        """Trim optional description; blank becomes null."""
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value


class CategoryData(FrontendUiFields):
    """Category representation for API responses."""

    id: str = Field(..., description="Category UUID.")
    category_name: str = Field(..., description="Category display name.")
    name: str = Field(..., description="Alias for category_name for UI bindings.")
    title: str = Field(..., description="Alias for category_name for table title column.")
    description: str | None = Field(default=None, description="Optional description.")
    status: Literal["active", "inactive"] = Field(
        ...,
        description="Category status.",
        examples=["active"],
    )
    created_date: str = Field(
        ...,
        description="Category created timestamp (ISO 8601 UTC).",
        examples=["2023-10-01T00:00:00Z"],
    )

    @classmethod
    def from_category(cls, category: Category) -> Self:
        """Map ORM entity to response DTO."""
        return cls(
            id=str(category.id),
            category_name=category.category_name,
            name=category.category_name,
            title=category.category_name,
            description=category.description,
            status="active" if category.is_active else "inactive",
            created_date=format_iso_datetime(category.created_at),
        )


class CategoryListData(BaseModel):
    """Paginated category list payload."""

    categories: list[CategoryData] = Field(..., description="Categories for the current page.")
    items: list[CategoryData] = Field(
        ...,
        description="Alias of categories for standard pagination clients.",
    )
    total_count: int = Field(..., description="Total categories matching the query.")
    page: int
    limit: int
    total: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def from_page(
        cls,
        categories: list[Category],
        *,
        total: int,
        page: int,
        limit: int,
    ) -> Self:
        """Build list response with pagination metadata."""
        mapped = [CategoryData.from_category(item) for item in categories]
        meta = PageMeta.from_total(total=total, page=page, limit=limit)
        return cls(
            categories=mapped,
            items=mapped,
            total_count=total,
            page=meta.page,
            limit=meta.limit,
            total=meta.total,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_previous=meta.has_previous,
        )


class CategoryCreateSuccessResponse(ApiSuccessResponse[CategoryData]):
    """201 response for category creation."""


class CategoryUpdateSuccessResponse(ApiSuccessResponse[CategoryData]):
    """200 response for category update."""


class CategoryListSuccessResponse(ApiSuccessResponse[CategoryListData]):
    """200 response for category list."""