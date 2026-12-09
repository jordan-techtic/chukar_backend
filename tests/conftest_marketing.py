"""Shared fixtures for marketing team member API tests."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.models.user import User, UserRole


@pytest.fixture
def marketing_member_client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """Authenticated marketing team member client with in-memory DB."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = session_factory()
    member = User(
        id=uuid.uuid4(),
        email="member@calendarflow.io",
        first_name="Member",
        last_name="User",
        hashed_password=hash_password("Str0ng!Pass"),
        role=UserRole.MARKETING_TEAM_MEMBER.value,
        is_active=True,
    )
    outsider = User(
        id=uuid.uuid4(),
        email="outsider@example.com",
        first_name="Other",
        last_name="Role",
        hashed_password=hash_password("Str0ng!Pass"),
        role="other_role",
        is_active=True,
    )
    db.add_all([member, outsider])
    db.commit()

    settings = Settings(jwt_secret="test-secret-key-32chars-minimum!!")
    monkeypatch.setenv("JWT_SECRET", settings.jwt_secret)
    get_settings.cache_clear()

    member_token = create_access_token(member.id, settings=settings)
    outsider_token = create_access_token(outsider.id, settings=settings)

    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        client.member_headers = {"Authorization": f"Bearer {member_token}"}
        client.outsider_headers = {"Authorization": f"Bearer {outsider_token}"}
        yield client
    get_settings.cache_clear()
    app.dependency_overrides.clear()