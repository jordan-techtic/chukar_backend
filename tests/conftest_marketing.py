"""Fixtures for Marketing Team Member API tests."""

from decimal import Decimal

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.clients.klaviyo_client import AudienceBreakdownMetrics, EmailPerformanceMetrics
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import get_db, get_engine
from app.main import create_app
from app.models.user import User, UserRole

_PASSWORD = "Str0ng!Pass"


@pytest.fixture(autouse=True)
def _mock_third_party_services(mocker) -> None:
    """Prevent real HTTP calls to SendGrid and Klaviyo during integration tests."""
    mocker.patch(
        "app.clients.sendgrid_client.SendGridClient.send_user_invite_email",
        return_value=None,
    )
    mocker.patch(
        "app.clients.sendgrid_client.SendGridClient.send_activity_email_notification",
        return_value=None,
    )
    mocker.patch(
        "app.services.activity_notification_service.ActivityNotificationService.notify_activity_created",
        return_value=None,
    )
    mocker.patch(
        "app.clients.klaviyo_client.KlaviyoClient.fetch_email_performance",
        return_value=EmailPerformanceMetrics(
            opens=120,
            clicks=45,
            conversions=8,
            revenue="4500.00",
        ),
    )
    mocker.patch(
        "app.clients.klaviyo_client.KlaviyoClient.fetch_audience_breakdown",
        return_value=AudienceBreakdownMetrics(
            total_recipients=1000,
            bounced=12,
            unsubscribed=5,
        ),
    )
    mocker.patch(
        "app.clients.klaviyo_client.KlaviyoClient.fetch_campaign_revenue",
        side_effect=lambda campaign_codes, *, year: {
            code: Decimal("4500.00") for code in campaign_codes
        },
    )


@pytest.fixture(autouse=True)
def _block_real_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Fail loudly if any test reaches the real network through httpx.

    Integration clients must be exercised with ``httpx.MockTransport``; the FastAPI
    TestClient uses its own in-process transport and is unaffected.
    """

    def _refuse(self, request):  # type: ignore[no-untyped-def]
        raise RuntimeError(f"Real network call attempted in tests: {request.method} {request.url}")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", _refuse)


@pytest.fixture
def marketing_tables() -> None:
    """Create ORM tables for marketing tests."""
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def marketing_session(marketing_tables) -> Session:
    """Yield a database session bound to the test engine."""
    session_factory = sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


def _seed_user(session: Session, **kwargs: object) -> User:
    """Insert a user row and return the refreshed entity."""
    user = User(**kwargs)
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


@pytest.fixture
def admin_user(marketing_session: Session) -> User:
    """Admin-equivalent: marketing team member with full module access."""
    return _seed_user(
        marketing_session,
        email="admin@test.com",
        first_name="Admin",
        last_name="User",
        hashed_password=hash_password("TestAdmin123!"),
        role=UserRole.MARKETING_TEAM_MEMBER.value,
        management_role="Admin",
        is_active=True,
    )


@pytest.fixture
def regular_user(marketing_session: Session) -> User:
    """Standard marketing team member."""
    return _seed_user(
        marketing_session,
        email="user@test.com",
        first_name="Regular",
        last_name="User",
        hashed_password=hash_password(_PASSWORD),
        role=UserRole.MARKETING_TEAM_MEMBER.value,
        management_role="User",
        is_active=True,
    )


@pytest.fixture
def viewer_user(marketing_session: Session) -> User:
    """Viewer-equivalent: authenticated user without marketing role (403 on MTM routes)."""
    return _seed_user(
        marketing_session,
        email="viewer@test.com",
        first_name="Viewer",
        last_name="User",
        hashed_password=hash_password("TestViewer123!"),
        role=UserRole.OTHER.value,
        management_role="User",
        is_active=True,
    )


@pytest.fixture
def inactive_user(marketing_session: Session) -> User:
    """Inactive account (401 on authenticated routes)."""
    return _seed_user(
        marketing_session,
        email="inactive@test.com",
        first_name="Inactive",
        last_name="User",
        hashed_password=hash_password(_PASSWORD),
        role=UserRole.MARKETING_TEAM_MEMBER.value,
        is_active=False,
    )


@pytest.fixture
def new_user_registration_payload() -> dict[str, str]:
    """Credentials for a user not yet inserted (registration-style data)."""
    return {
        "email": "newuser@test.com",
        "password": "NewUser123!",
        "first_name": "New",
        "last_name": "User",
    }


@pytest.fixture
def marketing_member_user(regular_user: User) -> User:
    """Backward-compatible alias for the primary marketing member."""
    return regular_user


@pytest.fixture
def other_user(viewer_user: User) -> User:
    """Backward-compatible alias for non-marketing user."""
    return viewer_user


def _auth_headers(user: User) -> dict[str, str]:
    """Build bearer authorization headers for a user id."""
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin_headers(admin_user: User) -> dict[str, str]:
    """Bearer token for admin-equivalent user."""
    return _auth_headers(admin_user)


@pytest.fixture
def member_headers(regular_user: User) -> dict[str, str]:
    """Bearer token for marketing team member."""
    return _auth_headers(regular_user)


@pytest.fixture
def viewer_headers(viewer_user: User) -> dict[str, str]:
    """Bearer token for viewer-equivalent (wrong role)."""
    return _auth_headers(viewer_user)


@pytest.fixture
def inactive_headers(inactive_user: User) -> dict[str, str]:
    """Bearer token for inactive user."""
    return _auth_headers(inactive_user)


@pytest.fixture
def outsider_headers(viewer_headers: dict[str, str]) -> dict[str, str]:
    """Alias for wrong-role headers."""
    return viewer_headers


@pytest.fixture
def marketing_member_client(
    marketing_tables,
    marketing_session: Session,
    regular_user: User,
) -> TestClient:
    """Authenticated marketing team member client with shared in-memory DB."""

    def override_get_db():
        try:
            yield marketing_session
        finally:
            pass

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


@pytest.fixture
def api_db_client(marketing_tables, marketing_session: Session) -> TestClient:
    """Test client with DB override but no default Authorization header."""

    def override_get_db():
        try:
            yield marketing_session
        finally:
            pass

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)