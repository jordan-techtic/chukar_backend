"""Calendar note API schemas."""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.calendar_note import CalendarNote
from app.schemas.common import ApiSuccessResponse
from app.schemas.frontend_compat import FrontendUiFields


class CalendarNoteCreateRequest(BaseModel):
    """POST /marketing-team-member/calendar/notes body."""

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "examples": [
                {
                    "title": "Campaign reminder",
                    "content": "Finalize Halloween assets by Sept 20.",
                }
            ]
        },
    )

    title: str = Field(
        ...,
        min_length=1,
        max_length=120,
        description="Note title (1–120 characters).",
        examples=["Campaign reminder"],
    )
    content: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Note body (1–1000 characters).",
        examples=["Finalize Halloween assets by Sept 20."],
    )

    @field_validator("title", "content", mode="before")
    @classmethod
    def strip_fields(cls, value: object) -> object:
        """Trim string fields."""
        if isinstance(value, str):
            return value.strip()
        return value


class CalendarNoteUpdateRequest(BaseModel):
    """PUT /marketing-team-member/calendar/notes/{id} body."""

    model_config = ConfigDict(extra="ignore")

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=120,
        description="Updated title.",
    )
    content: str | None = Field(
        default=None,
        min_length=1,
        max_length=1000,
        description="Updated content.",
    )

    @field_validator("title", "content", mode="before")
    @classmethod
    def strip_fields(cls, value: object) -> object:
        """Trim string fields when provided."""
        if isinstance(value, str):
            return value.strip()
        return value


class CalendarNoteData(FrontendUiFields):
    """Note response payload."""

    id: str = Field(..., description="Note UUID.")
    title: str = Field(..., description="Note title.")
    content: str = Field(..., description="Note content.")
    description: str = Field(..., description="Alias of content for calendar UI.")
    name: str = Field(..., description="Alias of title for list bindings.")

    @classmethod
    def from_note(cls, note: CalendarNote) -> Self:
        """Map ORM note to API DTO."""
        return cls(
            id=str(note.id),
            title=note.title,
            name=note.title,
            content=note.content,
            description=note.content,
        )


class CalendarNoteCreateSuccessResponse(ApiSuccessResponse[CalendarNoteData]):
    """201 response for note creation."""


class CalendarNoteUpdateSuccessResponse(ApiSuccessResponse[CalendarNoteData]):
    """200 response for note update."""