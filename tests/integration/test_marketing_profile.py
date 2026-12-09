"""Integration tests for marketing team member profile APIs."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.models.user import User, UserRole
from tests.conftest import TEST_JWT_SECRET, bind_settings


@pytest.fixture
def profile_client() -> TestClient:
    """API client with in-memory database and authenticated user."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = session_factory()
    user = User(
        id=uuid.uuid4(),
        email="amy.morse@calendarflow.io",
        first_name="Amy",
        last_name="Morse",
        hashed_password=hash_password("Str0ng!Pass"),
        role=UserRole.MARKETING_TEAM_MEMBER.value,
        is_active=True,
    )
    other = User(
        id=uuid.uuid4(),
        email="taken@calendarflow.io",
        first_name="Taken",
        last_name="User",
        hashed_password=hash_password("Str0ng!Pass"),
        role=UserRole.MARKETING_TEAM_MEMBER.value,
        is_active=True,
    )
    db.add_all([user, other])
    db.commit()

    settings = Settings(jwt_secret=TEST_JWT_SECRET, environment="test")
    token = create_access_token(user.id, settings=settings)
    auth_header = {"Authorization": f"Bearer {token}"}

    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    bind_settings(app, settings)
    with TestClient(app) as client:
        client.headers.update(auth_header)
        client.user_id = user.id
        yield client
    app.dependency_overrides.clear()


def test_put_profile_success(profile_client: TestClient) -> None:
    """Profile update returns 200 and updated fields."""
    response = profile_client.put(
        "/api/v1/marketing-team-member/profile",
        json={
            "first_name": "Amy",
            "last_name": "Morse",
            "email": "amy.updated@calendarflow.io",
            "phone_number": "+01 54545 45454",
            "bio": "Updated bio",
            "unrecognized_field": "ignored",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["message"] == "Profile updated successfully."
    assert body["data"]["email"] == "amy.updated@calendarflow.io"
    assert body["data"]["bio"] == "Updated bio"


def test_put_profile_validation_error(profile_client: TestClient) -> None:
    """Missing required fields return 422 detail envelope."""
    response = profile_client.put(
        "/api/v1/marketing-team-member/profile",
        json={"first_name": "", "last_name": "Morse", "email": "not-an-email"},
    )
    assert response.status_code == 422
    assert "detail" in response.json()


def test_put_profile_duplicate_email_conflict(profile_client: TestClient) -> None:
    """Duplicate email returns 409."""
    response = profile_client.put(
        "/api/v1/marketing-team-member/profile",
        json={
            "first_name": "Amy",
            "last_name": "Morse",
            "email": "taken@calendarflow.io",
        },
    )
    assert response.status_code == 409
    assert "detail" in response.json()


def test_patch_password_success(profile_client: TestClient) -> None:
    """Password change succeeds with valid credentials."""
    response = profile_client.patch(
        "/api/v1/marketing-team-member/profile/password",
        json={
            "current_password": "Str0ng!Pass",
            "new_password": "NewStr0ng!1",
            "confirm_password": "NewStr0ng!1",
        },
    )
    assert response.status_code == 200
    assert response.json()["message"] == "Password changed successfully."


def test_patch_password_mismatch_returns_400(profile_client: TestClient) -> None:
    """Mismatched confirm password returns 400."""
    response = profile_client.patch(
        "/api/v1/marketing-team-member/profile/password",
        json={
            "current_password": "Str0ng!Pass",
            "new_password": "NewStr0ng!1",
            "confirm_password": "Different!1",
        },
    )
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert detail["code"] == "PASSWORD_MISMATCH"


def test_patch_password_wrong_current_returns_401(profile_client: TestClient) -> None:
    """Incorrect current password returns 401."""
    response = profile_client.patch(
        "/api/v1/marketing-team-member/profile/password",
        json={
            "current_password": "WrongPass!1",
            "new_password": "NewStr0ng!1",
            "confirm_password": "NewStr0ng!1",
        },
    )
    assert response.status_code == 401


def test_unauthenticated_returns_401() -> None:
    """Requests without token return 401."""
    with TestClient(create_app()) as client:
        response = client.put(
            "/api/v1/marketing-team-member/profile",
            json={"first_name": "A", "last_name": "B", "email": "a@b.com"},
        )
    assert response.status_code == 401