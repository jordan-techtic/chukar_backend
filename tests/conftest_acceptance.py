"""Hermetic database and five-user fixtures for ticket acceptance tests."""

from __future__ import annotations

import os
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.models.user import User, UserRole
from tests.conftest import bind_settings, reset_settings_caches

TEST_PASSWORD = "TestAdmin123!"
JWT_TEST_SECRET = "test-secret-key-32chars-minimum!!"
NEW_USER_REGISTRATION = {
    "email": "newuser@test.com",
    "password": "NewUser123!",
    "first_name": "New",
    "last_name": "User",
}


def resolve_test_database_url() -> str:
    """Prefer TEST_DATABASE_URL; default to in-memory SQLite for hermetic CI."""
    return os.environ.get("TEST_DATABASE_URL", "sqlite://")


def _make_engine(database_url: str):
    if database_url.startswith("sqlite"):
        return create_engine(
            database_url,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    return create_engine(database_url, pool_pre_ping=True)


def _truncate_all(engine) -> None:
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())


@pytest.fixture
def test_engine():
    """Create schema once per test; tear down rows after."""
    url = resolve_test_database_url()
    engine = _make_engine(url)
    Base.metadata.create_all(engine)
    yield engine
    _truncate_all(engine)
    if url.startswith("sqlite"):
        Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def session_factory(test_engine):
    return sessionmaker(bind=test_engine, autoflush=False, autocommit=False)


@pytest.fixture
def seeded_users(session_factory) -> dict[str, User]:
    """Insert five users covering admin/member/viewer/inactive (+ new user is not inserted)."""
    db: Session = session_factory()
    accounts = {
        "admin": User(
            id=uuid.uuid4(),
            email="admin@test.com",
            first_name="Admin",
            last_name="User",
            hashed_password=hash_password(TEST_PASSWORD),
            role=UserRole.MARKETING_TEAM_MEMBER.value,
            is_active=True,
        ),
        "member": User(
            id=uuid.uuid4(),
            email="user@test.com",
            first_name="Regular",
            last_name="Member",
            hashed_password=hash_password("TestUser123!"),
            role=UserRole.MARKETING_TEAM_MEMBER.value,
            is_active=True,
        ),
        "viewer": User(
            id=uuid.uuid4(),
            email="viewer@test.com",
            first_name="View",
            last_name="Only",
            hashed_password=hash_password("TestViewer123!"),
            role="viewer",
            is_active=True,
        ),
        "inactive": User(
            id=uuid.uuid4(),
            email="inactive@test.com",
            first_name="Inactive",
            last_name="User",
            hashed_password=hash_password(TEST_PASSWORD),
            role=UserRole.MARKETING_TEAM_MEMBER.value,
            is_active=False,
        ),
        "conflict": User(
            id=uuid.uuid4(),
            email="taken@calendarflow.io",
            first_name="Taken",
            last_name="Email",
            hashed_password=hash_password(TEST_PASSWORD),
            role=UserRole.MARKETING_TEAM_MEMBER.value,
            is_active=True,
        ),
    }
    db.add_all(accounts.values())
    db.commit()
    for user in accounts.values():
        db.refresh(user)
    db.close()
    return accounts


def _token_for(user: User, settings: Settings) -> str:
    return create_access_token(user.id, settings=settings)


def _expired_token(user: User, settings: Settings) -> str:
    expired = datetime.now(UTC) - timedelta(minutes=5)
    payload = {"sub": str(user.id), "exp": expired}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


@pytest.fixture
def acceptance_client(session_factory, seeded_users, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """FastAPI client with dependency overrides and auth header helpers."""
    settings = Settings(jwt_secret=JWT_TEST_SECRET, environment="test")
    monkeypatch.setenv("JWT_SECRET", JWT_TEST_SECRET)
    reset_settings_caches()

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    bind_settings(app, settings)

    tokens = {key: _token_for(user, settings) for key, user in seeded_users.items()}

    with TestClient(app) as client:
        client.settings = settings
        client.users = seeded_users
        client.admin_headers = {"Authorization": f"Bearer {tokens['admin']}"}
        client.member_headers = {"Authorization": f"Bearer {tokens['member']}"}
        client.viewer_headers = {"Authorization": f"Bearer {tokens['viewer']}"}
        client.inactive_headers = {"Authorization": f"Bearer {tokens['inactive']}"}
        client.expired_headers = {
            "Authorization": f"Bearer {_expired_token(seeded_users['admin'], settings)}"
        }
        client.new_user = NEW_USER_REGISTRATION
        yield client

    reset_settings_caches()
    app.dependency_overrides.clear()
