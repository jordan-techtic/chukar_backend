"""Calendar event API schemas."""

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import ApiSuccessResponse
from app.schemas.pagination import PaginationMeta


class EventCreateRequest(BaseModel):
    """Create week-calendar event payload."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "title": "Great Prosser Balloon Rally",
                "start_date": "2023-09-01T00:00:00Z",
                "end_date": "2023-09-01T23:59:59Z",
                "description": "Annual hot air balloon festival",
            }
        },
    )

    title: str = Field(..., min_length=1, max_length=255, description="Event title.")
    start_date: str = Field(..., description="Start datetime (ISO 8601).")
    end_date: str = Field(..., description="End datetime (ISO 8601).")
    description: str | None = Field(default=None, description="Optional event description.")

    @field_validator("title", mode="before")
    @classmethod
    def strip_title(cls, value: object) -> object:
        """Trim event title."""
        if isinstance(value, str):
            return value.strip()
        return value


class EventUpdateRequest(BaseModel):
    """Partial update for a calendar event."""

    title: str | None = Field(default=None, min_length=1, max_length=255)
    start_date: str | None = Field(default=None, description="Start datetime (ISO 8601).")
    end_date: str | None = Field(default=None, description="End datetime (ISO 8601).")
    description: str | None = Field(default=None, description="Optional description.")

    @field_validator("title", mode="before")
    @classmethod
    def strip_title(cls, value: object) -> object:
        """Trim title when provided."""
        if isinstance(value, str):
            stripped = value.strip()
            return stripped if stripped else value
        return value

    @model_validator(mode="after")
    def at_least_one_field(self) -> "EventUpdateRequest":
        """Require at least one field on update."""
        if not any(
            field is not None
            for field in (
                self.title,
                self.start_date,
                self.end_date,
                self.description,
            )
        ):
            raise ValueError("At least one field must be provided to update an event.")
        return self


class EventResponse(BaseModel):
    """Single calendar event."""

    id: str
    title: str
    start_date: str
    end_date: str
    description: str | None = None


class EventListData(BaseModel):
    """Paginated event list."""

    events: list[EventResponse]
    items: list[EventResponse]
    total_count: int
    total: int
    page: int
    limit: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def from_page(cls, events: list[EventResponse], pagination: PaginationMeta) -> "EventListData":
        """Build list payload from page rows and pagination metadata."""
        return cls(
            events=events,
            items=events,
            total_count=pagination.total_count,
            total=pagination.total,
            page=pagination.page,
            limit=pagination.limit,
            total_pages=pagination.total_pages,
            has_next=pagination.has_next,
            has_previous=pagination.has_previous,
        )


class EventCreateSuccessResponse(ApiSuccessResponse[EventResponse]):
    """201 response for event creation."""


class EventUpdateSuccessResponse(ApiSuccessResponse[EventResponse]):
    """200 response for event update."""


class EventListSuccessResponse(ApiSuccessResponse[EventListData]):
    """200 response for event list."""