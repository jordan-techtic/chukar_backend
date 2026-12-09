"""Unit tests for UserProfileService."""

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
def service_with_users() -> tuple[UserProfileService, User, User]:
    """Service with primary user and conflicting email user."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    primary = User(
        id=uuid.uuid4(),
        email="primary@example.com",
        first_name="Primary",
        last_name="User",
        hashed_password=hash_password("Str0ng!Pass"),
        role=UserRole.MARKETING_TEAM_MEMBER.value,
        is_active=True,
    )
    other = User(
        id=uuid.uuid4(),
        email="other@example.com",
        first_name="Other",
        last_name="User",
        hashed_password=hash_password("Str0ng!Pass"),
        role=UserRole.MARKETING_TEAM_MEMBER.value,
        is_active=True,
    )
    session.add_all([primary, other])
    session.commit()
    service = UserProfileService(UserRepository(session))
    return service, primary, other


def test_update_profile_duplicate_email(service_with_users) -> None:
    """Duplicate email raises conflict."""
    service, primary, other = service_with_users
    payload = ProfileUpdateRequest(
        first_name="Primary",
        last_name="User",
        email=other.email,
    )
    with pytest.raises(ConflictError):
        service.update_profile(primary, payload)


def test_change_password_mismatch(service_with_users) -> None:
    """Password mismatch raises bad request."""
    service, primary, _ = service_with_users
    payload = PasswordChangeRequest(
        current_password="Str0ng!Pass",
        new_password="NewStr0ng!1",
        confirm_password="Mismatch!1",
    )
    with pytest.raises(BadRequestError):
        service.change_password(primary, payload)


def test_change_password_wrong_current(service_with_users) -> None:
    """Wrong current password raises unauthorized."""
    service, primary, _ = service_with_users
    payload = PasswordChangeRequest(
        current_password="Wrong!123",
        new_password="NewStr0ng!1",
        confirm_password="NewStr0ng!1",
    )
    with pytest.raises(UnauthorizedError):
        service.change_password(primary, payload)