"""Unit tests for social post service."""

import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.exceptions.domain import NotFoundError
from app.models.social_post import SocialPost
from app.repositories.social_post_repository import SocialPostRepository
from app.schemas.social_post import SocialPostCreateRequest, SocialPostUpdateRequest
from app.services.social_post_service import SocialPostService
from app.utils.datetime_parse import parse_iso_datetime


@pytest.fixture
def social_post_service() -> tuple[SocialPostService, Session]:
    """Service backed by in-memory SQLite."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = session_factory()
    service = SocialPostService(SocialPostRepository(session))
    yield service, session
    session.close()
    Base.metadata.drop_all(engine)


def test_create_post_success(social_post_service: tuple[SocialPostService, Session]) -> None:
    """Valid payload creates a social post."""
    service, _session = social_post_service
    post = service.create_post(
        SocialPostCreateRequest(
            title="Rally",
            content="Join us!",
            event_date="2023-09-01T00:00:00Z",
            image_url="https://example.com/image.jpg",
        ),
        created_by_id=None,
    )
    assert post.title == "Rally"
    assert post.image_url == "https://example.com/image.jpg"


def test_get_post_not_found(social_post_service: tuple[SocialPostService, Session]) -> None:
    """Missing post raises not found."""
    service, _session = social_post_service
    with pytest.raises(NotFoundError) as exc:
        service.get_post(uuid.uuid4())
    assert exc.value.code == "SOCIAL_POST_NOT_FOUND"


def test_update_post_not_found(social_post_service: tuple[SocialPostService, Session]) -> None:
    """Update missing post raises not found."""
    service, _session = social_post_service
    with pytest.raises(NotFoundError):
        service.update_post(
            uuid.uuid4(),
            SocialPostUpdateRequest(
                title="T",
                content="C",
                event_date="2023-09-01T00:00:00Z",
            ),
        )


def test_delete_post_success(social_post_service: tuple[SocialPostService, Session]) -> None:
    """Delete soft-deletes the post."""
    service, session = social_post_service
    post = SocialPost(
        title="Old",
        content="Body",
        event_date=parse_iso_datetime("2023-09-01T00:00:00Z"),
        is_active=True,
    )
    session.add(post)
    session.commit()
    session.refresh(post)
    service.delete_post(post.id)
    assert SocialPostRepository(session).get_by_id(post.id) is None