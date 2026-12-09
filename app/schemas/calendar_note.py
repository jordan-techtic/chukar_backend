"""Calendar note API schemas."""

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import ApiSuccessResponse


class NoteCreateRequest(BaseModel):
    """Create calendar note payload."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "title": "Halloween deadline",
                "content": "All Halloween promotional content must be finalized by Sept 20.",
            }
        },
    )

    title: str = Field(..., min_length=1, max_length=120)
    content: str = Field(..., min_length=1, max_length=1000)

    @field_validator("title", "content", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> object:
        """Trim text fields."""
        if isinstance(value, str):
            return value.strip()
        return value


class NoteUpdateRequest(BaseModel):
    """Partial update for a calendar note."""

    title: str | None = Field(default=None, min_length=1, max_length=120)
    content: str | None = Field(default=None, min_length=1, max_length=1000)

    @field_validator("title", "content", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> object:
        """Trim optional text fields."""
        if isinstance(value, str):
            return value.strip()
        return value

    @model_validator(mode="after")
    def at_least_one_field(self) -> "NoteUpdateRequest":
        """Require at least one field on update."""
        if self.title is None and self.content is None:
            raise ValueError("At least one field must be provided to update a note.")
        return self


class NoteResponse(BaseModel):
    """Calendar note representation."""

    id: str
    title: str
    content: str


class NoteCreateSuccessResponse(ApiSuccessResponse[NoteResponse]):
    """201 response for note creation."""


class NoteUpdateSuccessResponse(ApiSuccessResponse[NoteResponse]):
    """200 response for note update."""