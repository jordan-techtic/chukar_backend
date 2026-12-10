"""Shared fixtures for marketing team member API tests."""

from __future__ import annotations

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
import app.models  # noqa: F401 — register ORM tables for metadata.create_all
from app.models.user import User, UserRole


@pytest.fixture
def marketing_member_client(monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    """Authenticated marketing team member client with in-memory DB."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()
    member = User(
        email="member@calendarflow.io",
        username="member@calendarflow.io",
        hashed_password=hash_password("Str0ng!Pass"),
        role=UserRole.marketing_team_member,
        team_role="Admin",
        first_name="Member",
        last_name="User",
        is_active=True,
    )
    outsider = User(
        email="outsider@example.com",
        username="outsider@example.com",
        hashed_password=hash_password("Str0ng!Pass"),
        role=UserRole.viewer,
        team_role="User",
        first_name="Other",
        last_name="Role",
        is_active=True,
    )
    db.add(member)
    db.add(outsider)
    db.commit()
    db.refresh(member)

    def override_get_db() -> Generator[Session, None, None]:
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    member_token = create_access_token(str(member.id))
    outsider_token = create_access_token(str(outsider.id))
    client.member_headers = {"Authorization": f"Bearer {member_token}"}  # type: ignore[attr-defined]
    client.outsider_headers = {"Authorization": f"Bearer {outsider_token}"}  # type: ignore[attr-defined]

    yield client
    app.dependency_overrides.clear()
    db.close()
    engine.dispose()