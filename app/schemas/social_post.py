"""Social post API schemas."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, Field, HttpUrl, field_validator

from app.utils.datetime_parse import parse_iso8601_datetime


class SocialPostWriteRequest(BaseModel):
    """Shared create/update payload for social posts."""

    model_config = {
        "json_schema_extra": {
            "example": {
                "title": "Great Prosser Balloon Rally",
                "content": "Join us for the Great Prosser Balloon Rally!",
                "event_date": "2023-09-01T00:00:00Z",
                "image_url": "https://example.com/image.jpg",
            }
        }
    }

    title: str = Field(..., min_length=1, max_length=255, description="Social post title.")
    content: str = Field(..., min_length=1, max_length=5000, description="Post body content.")
    event_date: str = Field(
        ...,
        description="Scheduled event datetime in ISO 8601 format.",
        examples=["2023-09-01T00:00:00Z"],
    )
    image_url: HttpUrl | None = Field(
        default=None,
        description="Optional cover image URL.",
        examples=["https://example.com/image.jpg"],
    )

    @field_validator("title", "content", "event_date", mode="before")
    @classmethod
    def trim_text(cls, value: Any) -> Any:
        """Trim string fields."""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("event_date")
    @classmethod
    def validate_event_date(cls, value: str) -> str:
        """Ensure event_date is valid ISO 8601."""
        try:
            parse_iso8601_datetime(value)
        except ValueError as exc:
            raise ValueError("event_date must be a valid ISO 8601 date or datetime") from exc
        return value


class SocialPostCreateRequest(SocialPostWriteRequest):
    """Create social post payload."""


class SocialPostUpdateRequest(SocialPostWriteRequest):
    """Update social post payload (full replacement per ticket)."""


class SocialPostResponse(BaseModel):
    """Social post representation."""

    id: uuid.UUID
    title: str
    content: str = Field(description="Post body text.")
    description: str = Field(description="Alias of content for UI components.")
    event_date: str = Field(description="ISO 8601 UTC datetime string.")
    image_url: str | None = None
    image: str | None = Field(default=None, description="Alias of image_url for UI cover preview.")
    link: str | None = Field(default=None, description="Permalink for the post cover image.")

    @classmethod
    def from_entity(
        cls,
        *,
        entity_id: uuid.UUID,
        title: str,
        content: str,
        event_date: str,
        image_url: str | None,
    ) -> SocialPostResponse:
        """Build API response from primitive values."""
        return cls(
            id=entity_id,
            title=title,
            content=content,
            description=content,
            event_date=event_date,
            image_url=image_url,
            image=image_url,
            link=image_url,
        )


class SocialPostCreateSuccessResponse(BaseModel):
    """201 response for social post creation."""

    success: bool = True
    message: str = "Social post created successfully."
    data: SocialPostResponse


class SocialPostDetailSuccessResponse(BaseModel):
    """200 response for social post detail."""

    success: bool = True
    message: str = "Social post retrieved successfully."
    data: SocialPostResponse


class SocialPostUpdateSuccessResponse(BaseModel):
    """200 response for social post update."""

    success: bool = True
    message: str = "Social post updated successfully."
    data: SocialPostResponse