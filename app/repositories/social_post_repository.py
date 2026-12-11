"""Social post persistence queries."""

import uuid

from sqlalchemy.orm import Session

from app.models.social_post import SocialPost


class SocialPostRepository:
    """Data access for marketing social posts."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, post_id: uuid.UUID) -> SocialPost | None:
        """Load an active social post by id."""
        post = self._db.get(SocialPost, post_id)
        if post is None or not post.is_active:
            return None
        return post

    def create(self, post: SocialPost) -> SocialPost:
        """Persist a new social post."""
        self._db.add(post)
        self._db.commit()
        self._db.refresh(post)
        return post

    def save(self, post: SocialPost) -> SocialPost:
        """Commit changes to an existing social post."""
        self._db.add(post)
        self._db.commit()
        self._db.refresh(post)
        return post

    def soft_delete(self, post: SocialPost) -> None:
        """Mark a social post inactive."""
        post.is_active = False
        self._db.add(post)
        self._db.commit()