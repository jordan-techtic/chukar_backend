"""Social post business logic."""

import uuid

from app.exceptions.domain import NotFoundError
from app.models.social_post import SocialPost
from app.repositories.social_post_repository import SocialPostRepository
from app.schemas.social_post import SocialPostCreateRequest, SocialPostUpdateRequest
from app.services.audit_log_service import AuditLogService, audit_scope
from app.utils.datetime_parse import parse_iso_datetime


class SocialPostService:
    """Use cases for marketing social posts."""

    def __init__(
        self,
        post_repository: SocialPostRepository,
        audit_log_service: AuditLogService | None = None,
    ) -> None:
        self._posts = post_repository
        self._audit = audit_log_service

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
        """Create a social post after validation (audited; actor = created_by_id)."""
        with audit_scope(
            self._audit,
            user_id=created_by_id,
            action=f"Created social post {payload.title}",
            action_type="Create",
        ) as audit:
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
            audit.stage()
            return self._posts.create(post)

    def update_post(
        self,
        post_id: uuid.UUID,
        payload: SocialPostUpdateRequest,
        *,
        actor_user_id: uuid.UUID | None = None,
    ) -> SocialPost:
        """Update a social post or raise not found (audited)."""
        with audit_scope(
            self._audit,
            user_id=actor_user_id,
            action=f"Updated social post {payload.title}",
            action_type="Update",
        ) as audit:
            post = self.get_post(post_id)
            post.title = payload.title
            post.content = payload.content
            post.event_date = parse_iso_datetime(payload.event_date)
            post.image_url = str(payload.image_url) if payload.image_url is not None else None
            audit.stage()
            return self._posts.save(post)

    def delete_post(
        self,
        post_id: uuid.UUID,
        *,
        actor_user_id: uuid.UUID | None = None,
    ) -> None:
        """Soft-delete a social post (audited)."""
        with audit_scope(
            self._audit,
            user_id=actor_user_id,
            action=f"Deleted social post {post_id}",
            action_type="Delete",
        ) as audit:
            post = self.get_post(post_id)
            audit.stage(f"Deleted social post {post.title}")
            self._posts.soft_delete(post)