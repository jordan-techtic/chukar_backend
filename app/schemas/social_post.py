"""Social post API schemas."""

from typing import Annotated, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    UrlConstraints,
    field_validator,
    model_validator,
)

from app.models.social_post import SocialPost
from app.schemas.common import ApiSuccessResponse
from app.schemas.frontend_compat import FrontendUiFields
from app.utils.datetime_parse import format_iso_datetime, parse_iso_datetime

# social_posts.image_url is String(2048); HttpUrl alone allows ~2083 chars.
ImageUrl = Annotated[HttpUrl, UrlConstraints(max_length=2048)]


class SocialPostCreateRequest(BaseModel):
    """POST /marketing-team-member/social-posts body."""

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "examples": [
                {
                    "title": "Great Prosser Balloon Rally",
                    "content": "Join us for the Great Prosser Balloon Rally!",
                    "event_date": "2023-09-01T00:00:00Z",
                    "image_url": "https://example.com/image.jpg",
                }
            ]
        },
    )

    title: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Post title (1–255 characters).",
        examples=["Great Prosser Balloon Rally"],
    )
    content: str = Field(
        ...,
        min_length=1,
        max_length=5000,
        description="Post body (1–5000 characters).",
        examples=["Join us for the Great Prosser Balloon Rally!"],
    )
    event_date: str = Field(
        ...,
        description="Event datetime in ISO 8601 format.",
        examples=["2023-09-01T00:00:00Z"],
    )
    image_url: ImageUrl | None = Field(
        default=None,
        description="Optional cover image URL.",
        examples=["https://example.com/image.jpg"],
    )

    @field_validator("title", "content", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> object:
        """Trim string fields."""
        if isinstance(value, str):
            return value.strip()
        return value

    @model_validator(mode="after")
    def validate_event_date(self) -> Self:
        """Ensure event_date is valid ISO 8601."""
        try:
            parse_iso_datetime(self.event_date)
        except ValueError as exc:
            raise ValueError("event_date must be a valid ISO 8601 datetime.") from exc
        return self


class SocialPostUpdateRequest(BaseModel):
    """PUT /marketing-team-member/social-posts/{id} body."""

    model_config = ConfigDict(extra="ignore")

    title: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Post title (1–255 characters).",
    )
    content: str = Field(
        ...,
        min_length=1,
        max_length=5000,
        description="Post body (1–5000 characters).",
    )
    event_date: str = Field(
        ...,
        description="Event datetime in ISO 8601 format.",
    )
    image_url: ImageUrl | None = Field(default=None, description="Optional cover image URL.")

    @field_validator("title", "content", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> object:
        """Trim string fields."""
        if isinstance(value, str):
            return value.strip()
        return value

    @model_validator(mode="after")
    def validate_event_date(self) -> Self:
        """Ensure event_date is valid ISO 8601."""
        try:
            parse_iso_datetime(self.event_date)
        except ValueError as exc:
            raise ValueError("event_date must be a valid ISO 8601 datetime.") from exc
        return self


class SocialPostData(FrontendUiFields):
    """Social post representation for API responses."""

    id: str = Field(..., description="Social post UUID.")
    title: str = Field(..., description="Post title.")
    content: str = Field(..., description="Post content.")
    description: str = Field(..., description="Alias of content for UI bindings.")
    event_date: str = Field(..., description="Event datetime in ISO 8601 UTC.")
    image_url: str | None = Field(default=None, description="Optional cover image URL.")
    image: str | None = Field(default=None, description="Alias of image_url for UI preview.")
    link: str | None = Field(
        default=None,
        description="Optional permalink for the social post detail modal.",
    )

    @classmethod
    def from_post(cls, post: SocialPost) -> Self:
        """Map ORM entity to response DTO."""
        image = post.image_url
        return cls(
            id=str(post.id),
            title=post.title,
            content=post.content,
            description=post.content,
            event_date=format_iso_datetime(post.event_date),
            image_url=image,
            image=image,
            link=image,
        )


class SocialPostCreateSuccessResponse(ApiSuccessResponse[SocialPostData]):
    """201 response for social post creation."""


class SocialPostUpdateSuccessResponse(ApiSuccessResponse[SocialPostData]):
    """200 response for social post update."""


class SocialPostDetailSuccessResponse(ApiSuccessResponse[SocialPostData]):
    """200 response for social post detail."""