"""Category API schemas."""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.category import Category
from app.schemas.common import ApiSuccessResponse
from app.schemas.frontend_compat import FrontendUiFields


class CategoryCreateRequest(BaseModel):
    """POST /marketing-team-member/categories body."""

    model_config = ConfigDict(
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
        max_length=120,
        description="Unique category name.",
        examples=["New Category"],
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


class CategoryData(FrontendUiFields):
    """Category representation for API responses."""

    id: str = Field(..., description="Category UUID.")
    category_name: str = Field(..., description="Category display name.")
    name: str = Field(..., description="Alias for category_name for UI bindings.")
    description: str | None = Field(default=None, description="Optional description.")

    @classmethod
    def from_category(cls, category: Category) -> Self:
        """Map ORM entity to response DTO."""
        return cls(
            id=str(category.id),
            category_name=category.category_name,
            name=category.category_name,
            description=category.description,
        )


class CategoryCreateSuccessResponse(ApiSuccessResponse[CategoryData]):
    """201 response for category creation."""