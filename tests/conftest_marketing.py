"""Shared fixtures for marketing team member API integration tests."""

from __future__ import annotations

from collections.abc import Generator
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
import app.models  # noqa: F401
from app.models.user import User, UserRole


def _make_engine():
    return create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )


@pytest.fixture(autouse=True)
def _mock_external_services(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent real SendGrid / analytics HTTP calls during API tests."""
    mock_sendgrid = MagicMock(return_value=None)
    monkeypatch.setattr(
        "app.clients.sendgrid_client.SendGridClient.send_event_notification",
        mock_sendgrid,
    )

@pytest.fixture
def marketing_member_client(monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    """TestClient with in-memory SQLite and five seeded user personas."""
    engine = _make_engine()
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()
    admin = User(
        email="admin@test.com",
        username="admin@test.com",
        hashed_password=hash_password("TestAdmin123!"),
        role=UserRole.marketing_team_member,
        team_role="Admin",
        first_name="Admin",
        last_name="User",
        is_active=True,
    )
    regular = User(
        email="user@test.com",
        username="user@test.com",
        hashed_password=hash_password("TestUser123!"),
        role=UserRole.viewer,
        team_role="User",
        first_name="Regular",
        last_name="User",
        is_active=True,
    )
    viewer = User(
        email="viewer@test.com",
        username="viewer@test.com",
        hashed_password=hash_password("TestViewer123!"),
        role=UserRole.viewer,
        team_role="User",
        first_name="View",
        last_name="Only",
        is_active=True,
    )
    inactive = User(
        email="inactive@test.com",
        username="inactive@test.com",
        hashed_password=hash_password("TestInactive123!"),
        role=UserRole.viewer,
        team_role="User",
        first_name="Inactive",
        last_name="User",
        is_active=False,
    )
    legacy_member = User(
        email="member@calendarflow.io",
        username="member@calendarflow.io",
        hashed_password=hash_password("Str0ng!Pass"),
        role=UserRole.marketing_team_member,
        team_role="Admin",
        first_name="Member",
        last_name="User",
        is_active=True,
    )
    db.add_all([admin, regular, viewer, inactive, legacy_member])
    db.commit()
    for row in (admin, regular, viewer, inactive, legacy_member):
        db.refresh(row)

    def override_get_db() -> Generator[Session, None, None]:
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    client.admin_headers = {"Authorization": f"Bearer {create_access_token(str(admin.id))}"}  # type: ignore[attr-defined]
    client.member_headers = {"Authorization": f"Bearer {create_access_token(str(legacy_member.id))}"}  # type: ignore[attr-defined]
    client.user_headers = {"Authorization": f"Bearer {create_access_token(str(regular.id))}"}  # type: ignore[attr-defined]
    client.viewer_headers = {"Authorization": f"Bearer {create_access_token(str(viewer.id))}"}  # type: ignore[attr-defined]
    client.inactive_headers = {"Authorization": f"Bearer {create_access_token(str(inactive.id))}"}  # type: ignore[attr-defined]
    client.outsider_headers = client.viewer_headers  # backward compatible alias

    yield client
    app.dependency_overrides.clear()
    db.close()
    engine.dispose()
