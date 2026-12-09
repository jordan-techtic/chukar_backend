"""Unit tests for auth dependency helpers."""


import pytest
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.dependencies.auth import get_current_user_optional
from app.exceptions.domain import UnauthorizedError
from app.models.user import User, UserRole
from tests.conftest import TEST_JWT_SECRET


@pytest.fixture
def db_session() -> Session:
    """In-memory SQLite session for auth tests."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


def test_get_current_user_optional_returns_user(db_session: Session) -> None:
    """Valid bearer token resolves to an active user."""
    user = User(
        email="user@example.com",
        hashed_password=hash_password("pw"),
        role=UserRole.MARKETING_TEAM_MEMBER.value,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    settings = Settings(jwt_secret=TEST_JWT_SECRET)
    token = create_access_token(user.id, settings=settings)
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    resolved = get_current_user_optional(credentials, db_session)
    assert resolved is not None
    assert resolved.id == user.id


def test_get_current_user_optional_missing_credentials_returns_none(db_session: Session) -> None:
    """Missing authorization header returns None."""
    assert get_current_user_optional(None, db_session) is None


def test_get_current_user_optional_invalid_token_raises(db_session: Session) -> None:
    """Invalid token raises unauthorized."""
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="bad.token.value")
    with pytest.raises(UnauthorizedError):
        get_current_user_optional(credentials, db_session)