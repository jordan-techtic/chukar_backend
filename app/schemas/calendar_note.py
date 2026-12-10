"""Calendar note API schemas for monthly calendar notes (CF-310)."""

from __future__ import annotations

import datetime
import uuid
from typing import Any, Self

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.pagination import PaginationMeta


class NoteCreateRequest(BaseModel):
    """Create calendar note payload."""

    model_config = {
        "json_schema_extra": {
            "example": {
                "title": "Note Title",
                "description": "Note Description",
            }
        }
    }

    title: str = Field(..., min_length=1, max_length=120, description="Note title.")
    description: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Note body text.",
    )

    @field_validator("title", "description", mode="before")
    @classmethod
    def trim_strings(cls, value: Any) -> Any:
        """Trim text fields."""
        if isinstance(value, str):
            return value.strip()
        return value


class NoteUpdateRequest(BaseModel):
    """Partial update for a calendar note."""

    title: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, min_length=1, max_length=500)

    @field_validator("title", "description", mode="before")
    @classmethod
    def trim_optional(cls, value: Any) -> Any:
        """Trim optional text fields."""
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> Self:
        """Require at least one field on update."""
        if self.title is None and self.description is None:
            raise ValueError("At least one field must be provided to update a note")
        return self


class NoteResponse(BaseModel):
    """Calendar note representation for list and detail responses."""

    id: uuid.UUID
    title: str
    description: str
    author: str = Field(description="Display name of the note author.")
    date: datetime.date = Field(description="Calendar date associated with the note (created date).")


class NoteListData(BaseModel):
    """Paginated note list payload."""

    notes: list[NoteResponse]
    items: list[NoteResponse] = Field(description="Alias of notes for pagination clients.")
    total: int
    total_count: int
    page: int
    limit: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def build(
        cls,
        notes: list[NoteResponse],
        meta: PaginationMeta,
    ) -> NoteListData:
        """Build list payload from note rows and pagination metadata."""
        return cls(
            notes=notes,
            items=notes,
            total=meta.total,
            total_count=meta.total_count,
            page=meta.page,
            limit=meta.limit,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_previous=meta.has_previous,
        )


class NoteCreateSuccessResponse(BaseModel):
    """201 response for note creation."""

    success: bool = True
    message: str = "Note created successfully."
    data: NoteResponse


class NoteUpdateSuccessResponse(BaseModel):
    """200 response for note update."""

    success: bool = True
    message: str = "Note updated successfully."
    data: NoteResponse


class NoteListSuccessResponse(BaseModel):
    """200 response for paginated note list."""

    success: bool = True
    message: str = "Notes retrieved successfully."
    data: NoteListData