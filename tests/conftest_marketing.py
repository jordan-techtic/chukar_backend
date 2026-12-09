"""Fixtures for Marketing Team Member API tests."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import get_db, get_engine
from app.main import create_app
from app.models.user import User, UserRole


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


@pytest.fixture
def marketing_member_user(marketing_session: Session) -> User:
    """Seed a marketing team member user."""
    user = User(
        email="member@calendarflow.io",
        first_name="Jane",
        last_name="Member",
        phone_number="+01 54545 45454",
        bio="Existing bio",
        hashed_password=hash_password("Str0ng!Pass"),
        role=UserRole.MARKETING_TEAM_MEMBER.value,
        is_active=True,
    )
    marketing_session.add(user)
    marketing_session.commit()
    marketing_session.refresh(user)
    return user


@pytest.fixture
def other_user(marketing_session: Session) -> User:
    """Seed another user for conflict tests."""
    user = User(
        email="other@calendarflow.io",
        first_name="Other",
        last_name="User",
        hashed_password=hash_password("Str0ng!Pass"),
        role=UserRole.OTHER.value,
        is_active=True,
    )
    marketing_session.add(user)
    marketing_session.commit()
    marketing_session.refresh(user)
    return user


@pytest.fixture
def outsider_headers(other_user: User) -> dict[str, str]:
    """Authorization header for a non-marketing user."""
    token = create_access_token(str(other_user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def member_headers(marketing_member_user: User) -> dict[str, str]:
    """Authorization header for the marketing member."""
    token = create_access_token(str(marketing_member_user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def marketing_member_client(
    marketing_tables,
    marketing_session: Session,
    marketing_member_user: User,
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