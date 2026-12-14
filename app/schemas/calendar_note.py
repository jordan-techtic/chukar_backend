"""Calendar note API schemas."""

from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.calendar_note import CalendarNote
from app.models.user import User
from app.schemas.common import ApiSuccessResponse
from app.schemas.frontend_compat import FrontendUiFields
from app.schemas.pagination import PageMeta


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


def format_note_author(user: User | None) -> str:
    """Format author display name (e.g. Emily R.)."""
    if user is None:
        return "Unknown"
    initial = user.last_name[:1] if user.last_name else ""
    suffix = f" {initial}." if initial else ""
    return f"{user.first_name}{suffix}"


def format_note_date(created_at: datetime) -> str:
    """Format note date as YYYY-MM-DD in UTC."""
    return created_at.date().isoformat()


class MarketingNoteCreateRequest(BaseModel):
    """POST /marketing-team-member/notes body."""

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "examples": [
                {
                    "title": "Note Title",
                    "description": "Note Description",
                }
            ]
        },
    )

    title: str = Field(
        ...,
        min_length=1,
        max_length=120,
        description="Note title (1–120 characters).",
        examples=["Note Title"],
    )
    description: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Note body (1–500 characters).",
        examples=["Note Description"],
    )

    @field_validator("title", "description", mode="before")
    @classmethod
    def strip_fields(cls, value: object) -> object:
        """Trim string fields."""
        if isinstance(value, str):
            return value.strip()
        return value


class MarketingNoteUpdateRequest(BaseModel):
    """PUT /marketing-team-member/notes/{id} body."""

    model_config = ConfigDict(extra="ignore")

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=120,
        description="Updated title.",
    )
    description: str | None = Field(
        default=None,
        min_length=1,
        max_length=500,
        description="Updated description.",
    )

    @field_validator("title", "description", mode="before")
    @classmethod
    def strip_fields(cls, value: object) -> object:
        """Trim string fields when provided."""
        if isinstance(value, str):
            return value.strip()
        return value


class MarketingNoteListQuery(BaseModel):
    """Query parameters for listing marketing notes."""

    search: str | None = Field(
        default=None,
        max_length=100,
        description="Search title and description (max 100 characters).",
    )
    page: int = Field(default=1, ge=1, description="Page number (1-based).")
    limit: int = Field(default=20, ge=1, le=100, description="Page size (max 100).")

    @property
    def offset(self) -> int:
        """SQL offset for the current page."""
        return (self.page - 1) * self.limit


class MarketingNoteData(FrontendUiFields):
    """Note payload for the monthly calendar notes screen."""

    id: str = Field(..., description="Note UUID.")
    title: str = Field(..., description="Note title.")
    description: str = Field(..., description="Note description.")
    author: str = Field(..., description="Author display name.", examples=["Emily R."])
    date: str = Field(..., description="Note date (YYYY-MM-DD).", examples=["2026-09-12"])
    name: str = Field(..., description="Alias of title for list bindings.")
    content: str = Field(..., description="Alias of description for calendar integrations.")

    @classmethod
    def from_note(
        cls,
        note: CalendarNote,
        *,
        author: str,
        date: str,
    ) -> Self:
        """Map ORM note to monthly notes API DTO."""
        return cls(
            id=str(note.id),
            title=note.title,
            name=note.title,
            description=note.content,
            content=note.content,
            author=author,
            date=date,
        )


class MarketingNoteListData(BaseModel):
    """Paginated note list for the monthly calendar notes screen."""

    notes: list[MarketingNoteData] = Field(..., description="Notes for the current page.")
    total_count: int = Field(..., description="Total notes matching the query.")
    page: int
    limit: int
    total: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def from_page(
        cls,
        notes: list[MarketingNoteData],
        *,
        total: int,
        page: int,
        limit: int,
    ) -> Self:
        """Build list response with pagination metadata."""
        meta = PageMeta.from_total(total=total, page=page, limit=limit)
        return cls(
            notes=notes,
            total_count=total,
            page=meta.page,
            limit=meta.limit,
            total=meta.total,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_previous=meta.has_previous,
        )


class MarketingNoteCreateSuccessResponse(ApiSuccessResponse[MarketingNoteData]):
    """201 response for monthly note creation."""


class MarketingNoteUpdateSuccessResponse(ApiSuccessResponse[MarketingNoteData]):
    """200 response for monthly note update."""


class MarketingNoteListSuccessResponse(ApiSuccessResponse[MarketingNoteListData]):
    """200 response for monthly note list."""