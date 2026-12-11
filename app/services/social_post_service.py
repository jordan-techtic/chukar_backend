"""Social post business logic."""

import uuid

from app.exceptions.domain import NotFoundError
from app.models.social_post import SocialPost
from app.repositories.social_post_repository import SocialPostRepository
from app.schemas.social_post import SocialPostCreateRequest, SocialPostUpdateRequest
from app.utils.datetime_parse import parse_iso_datetime


class SocialPostService:
    """Use cases for marketing social posts."""

    def __init__(self, post_repository: SocialPostRepository) -> None:
        self._posts = post_repository

    def get_post(self, post_id: uuid.UUID) -> SocialPost:
        """Return one social post or raise not found."""
        post = self._posts.get_by_id(post_id)
        if post is None:
            raise NotFoundError("Social post not found.", code="SOCIAL_POST_NOT_FOUND")
        return post

    def create_post(
        self,
        payload: SocialPostCreateRequest,
        *,
        created_by_id: uuid.UUID | None,
    ) -> SocialPost:
        """Create a social post after validation."""
        event_date = parse_iso_datetime(payload.event_date)
        image_url = str(payload.image_url) if payload.image_url is not None else None
        post = SocialPost(
            title=payload.title,
            content=payload.content,
            event_date=event_date,
            image_url=image_url,
            created_by_id=created_by_id,
            is_active=True,
        )
        return self._posts.create(post)

    def update_post(self, post_id: uuid.UUID, payload: SocialPostUpdateRequest) -> SocialPost:
        """Update a social post or raise not found."""
        post = self.get_post(post_id)
        post.title = payload.title
        post.content = payload.content
        post.event_date = parse_iso_datetime(payload.event_date)
        post.image_url = str(payload.image_url) if payload.image_url is not None else None
        return self._posts.save(post)

    def delete_post(self, post_id: uuid.UUID) -> None:
        """Soft-delete a social post."""
        post = self.get_post(post_id)
        self._posts.soft_delete(post)