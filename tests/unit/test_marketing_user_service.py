"""Unit tests for marketing user service."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.security import hash_password
from app.db.base import Base
from app.exceptions.domain import ConflictError
from app.models.user import User, UserRole
from app.schemas.marketing_user import UserInviteRequest
from app.schemas.pagination import PaginationParams
from app.services.marketing_user_service import MarketingUserService


@pytest.fixture
def db_session() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    session.add(
        User(
            email="existing@company.com",
            username="existing@company.com",
            hashed_password=hash_password("Str0ng!Pass"),
            role=UserRole.viewer,
            team_role="User",
            is_active=True,
        )
    )
    session.commit()
    yield session
    session.close()
    engine.dispose()


def test_invite_and_list_users(db_session: Session) -> None:
    service = MarketingUserService.from_session(db_session)
    invited = service.invite_user(
        UserInviteRequest(email="new.user@company.com", role="Admin"),
    )
    db_session.commit()
    assert invited.role == "Admin"

    listed = service.list_users(search="new.user", pagination=PaginationParams())
    assert listed.total_count == 1
    assert listed.users[0].email == "new.user@company.com"


def test_duplicate_email_conflict(db_session: Session) -> None:
    service = MarketingUserService.from_session(db_session)
    with pytest.raises(ConflictError):
        service.invite_user(UserInviteRequest(email="existing@company.com", role="User"))