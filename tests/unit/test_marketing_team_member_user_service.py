"""Unit tests for manage-users service."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.db.base import Base
from app.exceptions.domain import ConflictError
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.marketing_team_member_user import UserInviteRequest
from app.schemas.pagination import PaginationParams
from app.services.marketing_team_member_user_service import MarketingTeamMemberUserService


@pytest.fixture
def user_service() -> tuple[MarketingTeamMemberUserService, Session]:
    """Service backed by in-memory SQLite."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = session_factory()
    service = MarketingTeamMemberUserService(UserRepository(session))
    yield service, session
    session.close()
    Base.metadata.drop_all(engine)


def test_invite_user_success(user_service: tuple[MarketingTeamMemberUserService, Session]) -> None:
    """Valid invite creates a user."""
    service, _session = user_service
    user = service.invite_user(
        UserInviteRequest(email="new.person@company.com", role="User"),
    )
    assert user.email == "new.person@company.com"
    assert user.management_role == "User"


def test_invite_user_duplicate(user_service: tuple[MarketingTeamMemberUserService, Session]) -> None:
    """Duplicate email raises conflict."""
    service, session = user_service
    session.add(
        User(
            email="exists@company.com",
            first_name="Exists",
            last_name="User",
            hashed_password=hash_password("Password123!"),
            role=UserRole.OTHER.value,
            management_role="User",
            is_active=True,
        )
    )
    session.commit()

    with pytest.raises(ConflictError) as exc:
        service.invite_user(
            UserInviteRequest(email="exists@company.com", role="Admin"),
        )
    assert exc.value.code == "EMAIL_ALREADY_EXISTS"


def test_list_users_search(user_service: tuple[MarketingTeamMemberUserService, Session]) -> None:
    """List applies email search."""
    service, session = user_service
    session.add_all(
        [
            User(
                email="alpha@company.com",
                first_name="Alpha",
                last_name="One",
                hashed_password=hash_password("Password123!"),
                role=UserRole.OTHER.value,
                management_role="User",
                is_active=True,
            ),
            User(
                email="beta@company.com",
                first_name="Beta",
                last_name="Two",
                hashed_password=hash_password("Password123!"),
                role=UserRole.OTHER.value,
                management_role="Admin",
                is_active=True,
            ),
        ]
    )
    session.commit()

    rows, total = service.list_users(
        search="alpha@",
        pagination=PaginationParams(page=1, limit=20),
    )
    assert total == 1
    assert rows[0].email == "alpha@company.com"