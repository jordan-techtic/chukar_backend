"""Social post persistence."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.social_post import SocialPost


class SocialPostRepository:
    """Database access for social posts."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, post: SocialPost) -> SocialPost:
        """Persist a new social post."""
        self._db.add(post)
        self._db.flush()
        self._db.refresh(post)
        return post

    def get_active_by_id(self, post_id: uuid.UUID) -> SocialPost | None:
        """Return an active social post by id."""
        stmt = select(SocialPost).where(
            SocialPost.id == post_id,
            SocialPost.is_active.is_(True),
        )
        return self._db.scalars(stmt).first()

    def refresh(self, post: SocialPost) -> SocialPost:
        """Flush pending changes and reload the post."""
        self._db.flush()
        self._db.refresh(post)
        return post

    def soft_delete(self, post: SocialPost) -> None:
        """Mark a social post inactive."""
        post.is_active = False
        self._db.flush()