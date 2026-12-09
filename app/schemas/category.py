"""Category API schemas."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import ApiSuccessResponse


class CategoryCreateRequest(BaseModel):
    """Create category payload."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "category_name": "New Category",
                "description": "This is a new category for marketing activities.",
            }
        },
    )

    category_name: str = Field(
        ...,
        min_length=1,
        max_length=120,
        description="Unique category name (1–120 characters).",
        examples=["New Category"],
    )
    description: str | None = Field(
        default=None,
        max_length=255,
        description="Optional category description (max 255 characters).",
        examples=["This is a new category for marketing activities."],
    )

    @field_validator("category_name", mode="before")
    @classmethod
    def normalize_category_name(cls, value: object) -> object:
        """Trim surrounding whitespace before length validation."""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: object) -> object:
        """Trim description and treat blank as omitted."""
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            return stripped if stripped else None
        return value


class CategoryResponse(BaseModel):
    """Single category representation."""

    id: str = Field(..., description="Category UUID.")
    category_name: str = Field(..., description="Display name of the category.")
    description: str | None = Field(default=None, description="Category description.")
    name: str = Field(..., description="Alias of category_name for UI components.")

    @classmethod
    def from_values(
        cls,
        *,
        category_id: str,
        category_name: str,
        description: str | None,
    ) -> "CategoryResponse":
        """Build a response from primitive values."""
        return cls(
            id=category_id,
            category_name=category_name,
            description=description,
            name=category_name,
        )


class CategoryCreateSuccessResponse(ApiSuccessResponse[CategoryResponse]):
    """201 response for category creation."""