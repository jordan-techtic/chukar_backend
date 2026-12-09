"""Unit tests for user profile service."""

import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import hash_password
from app.db.base import Base
from app.exceptions.domain import BadRequestError, ConflictError, UnauthorizedError
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.marketing_team_member_profile import PasswordChangeRequest, ProfileUpdateRequest
from app.services.user_profile_service import UserProfileService


@pytest.fixture
def db_session() -> Session:
    """In-memory database session for service tests."""
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)


@pytest.fixture
def profile_service(db_session: Session) -> UserProfileService:
    """Profile service with repository."""
    return UserProfileService(UserRepository(db_session))


def test_update_profile_success(db_session: Session, profile_service: UserProfileService) -> None:
    """Profile fields persist on update."""
    user = User(
        email="amy@calendarflow.io",
        first_name="Amy",
        last_name="Morse",
        hashed_password=hash_password("Str0ng!Pass"),
        role=UserRole.MARKETING_TEAM_MEMBER.value,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()

    payload = ProfileUpdateRequest(
        first_name="Amy",
        last_name="Updated",
        email="amy.updated@calendarflow.io",
        phone_number="+01 11111 11111",
        bio="New bio",
    )
    updated = profile_service.update_profile(user, payload)
    assert updated.last_name == "Updated"
    assert updated.email == "amy.updated@calendarflow.io"


def test_update_profile_duplicate_email(
    db_session: Session, profile_service: UserProfileService
) -> None:
    """Duplicate email raises conflict."""
    user_a = User(
        id=uuid.uuid4(),
        email="a@calendarflow.io",
        first_name="A",
        last_name="A",
        hashed_password=hash_password("Str0ng!Pass"),
        role=UserRole.MARKETING_TEAM_MEMBER.value,
        is_active=True,
    )
    user_b = User(
        id=uuid.uuid4(),
        email="b@calendarflow.io",
        first_name="B",
        last_name="B",
        hashed_password=hash_password("Str0ng!Pass"),
        role=UserRole.MARKETING_TEAM_MEMBER.value,
        is_active=True,
    )
    db_session.add_all([user_a, user_b])
    db_session.commit()

    payload = ProfileUpdateRequest(
        first_name="B",
        last_name="B",
        email="a@calendarflow.io",
    )
    with pytest.raises(ConflictError) as exc:
        profile_service.update_profile(user_b, payload)
    assert exc.value.code == "EMAIL_ALREADY_EXISTS"


def test_change_password_mismatch(profile_service: UserProfileService) -> None:
    """Mismatched confirm password returns 400."""
    user = User(
        email="x@calendarflow.io",
        first_name="X",
        last_name="X",
        hashed_password=hash_password("Str0ng!Pass"),
        role=UserRole.MARKETING_TEAM_MEMBER.value,
        is_active=True,
    )
    payload = PasswordChangeRequest(
        current_password="Str0ng!Pass",
        new_password="NewStr0ng!Pass",
        confirm_password="Mismatch!1",
    )
    with pytest.raises(BadRequestError) as exc:
        profile_service.change_password(user, payload)
    assert exc.value.code == "PASSWORD_MISMATCH"


def test_change_password_wrong_current(
    db_session: Session, profile_service: UserProfileService
) -> None:
    """Wrong current password returns 401."""
    user = User(
        email="y@calendarflow.io",
        first_name="Y",
        last_name="Y",
        hashed_password=hash_password("Str0ng!Pass"),
        role=UserRole.MARKETING_TEAM_MEMBER.value,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()

    payload = PasswordChangeRequest(
        current_password="WrongPass!1",
        new_password="NewStr0ng!Pass",
        confirm_password="NewStr0ng!Pass",
    )
    with pytest.raises(UnauthorizedError) as exc:
        profile_service.change_password(user, payload)
    assert exc.value.code == "INVALID_CURRENT_PASSWORD"