"""Social post business logic."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.exceptions.domain import NotFoundError
from app.models.social_post import SocialPost
from app.repositories.social_post_repository import SocialPostRepository
from app.schemas.social_post import (
    SocialPostCreateRequest,
    SocialPostResponse,
    SocialPostUpdateRequest,
)
from app.utils.datetime_parse import format_iso8601_z, parse_iso8601_datetime


class SocialPostService:
    """CRUD operations for marketing social posts."""

    def __init__(self, repository: SocialPostRepository) -> None:
        self._repository = repository

    @classmethod
    def from_session(cls, db: Session) -> SocialPostService:
        """Build a service backed by the request-scoped session."""
        return cls(SocialPostRepository(db))

    def _to_response(self, post: SocialPost) -> SocialPostResponse:
        """Map ORM entity to API response."""
        image_url = post.image_url
        return SocialPostResponse.from_entity(
            entity_id=post.id,
            title=post.title,
            content=post.content,
            event_date=format_iso8601_z(post.event_date),
            image_url=image_url,
        )

    def get(self, post_id: uuid.UUID) -> SocialPostResponse:
        """Return a social post by id.

        Raises:
            NotFoundError: When the post does not exist or is inactive.
        """
        post = self._repository.get_active_by_id(post_id)
        if post is None:
            raise NotFoundError("Social post not found.")
        return self._to_response(post)

    def create(self, payload: SocialPostCreateRequest) -> SocialPostResponse:
        """Create a new social post."""
        event_dt = parse_iso8601_datetime(payload.event_date)
        entity = SocialPost(
            title=payload.title,
            content=payload.content,
            event_date=event_dt,
            image_url=str(payload.image_url) if payload.image_url is not None else None,
            is_active=True,
        )
        saved = self._repository.create(entity)
        return self._to_response(saved)

    def update(self, post_id: uuid.UUID, payload: SocialPostUpdateRequest) -> SocialPostResponse:
        """Replace fields on an existing social post.

        Raises:
            NotFoundError: When the post does not exist.
        """
        post = self._repository.get_active_by_id(post_id)
        if post is None:
            raise NotFoundError("Social post not found.")

        post.title = payload.title
        post.content = payload.content
        post.event_date = parse_iso8601_datetime(payload.event_date)
        post.image_url = str(payload.image_url) if payload.image_url is not None else None

        refreshed = self._repository.refresh(post)
        return self._to_response(refreshed)

    def delete(self, post_id: uuid.UUID) -> None:
        """Soft-delete a social post.

        Raises:
            NotFoundError: When the post does not exist.
        """
        post = self._repository.get_active_by_id(post_id)
        if post is None:
            raise NotFoundError("Social post not found.")
        self._repository.soft_delete(post)