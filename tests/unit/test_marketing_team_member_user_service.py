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


def _invite_request(**overrides: object) -> UserInviteRequest:
    """Build a valid invite request for unit tests."""
    data: dict[str, object] = {
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "new.person@company.com",
        "phone_number": "+1 555-0100",
        "role": "User",
        "bio": "Team member bio.",
        "terms_accepted": True,
    }
    data.update(overrides)
    return UserInviteRequest(**data)  # type: ignore[arg-type]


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


def test_invite_user_success_with_profile_fields(
    user_service: tuple[MarketingTeamMemberUserService, Session],
) -> None:
    """Valid invite persists profile fields."""
    service, _session = user_service
    user = service.invite_user(_invite_request())
    assert user.email == "new.person@company.com"
    assert user.first_name == "Jane"
    assert user.last_name == "Smith"
    assert user.phone_number == "+1 555-0100"
    assert user.bio == "Team member bio."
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
        service.invite_user(_invite_request(email="exists@company.com", role="Admin"))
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