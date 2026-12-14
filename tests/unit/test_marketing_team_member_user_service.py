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
from app.schemas.marketing_team_member_user import UserCreateRequest, UserInviteRequest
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


class _FakeMailer:
    """Records invite emails instead of calling SendGrid."""

    def __init__(self, result: object = True, error: Exception | None = None) -> None:
        self.calls: list[dict[str, object]] = []
        self._result = result
        self._error = error

    def send_user_invite_email(self, **kwargs: object) -> object:
        self.calls.append(kwargs)
        if self._error is not None:
            raise self._error
        return self._result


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
    service = MarketingTeamMemberUserService(UserRepository(session), sendgrid_client=_FakeMailer())
    yield service, session
    session.close()
    Base.metadata.drop_all(engine)


def test_invite_user_success_with_profile_fields(
    user_service: tuple[MarketingTeamMemberUserService, Session],
) -> None:
    """Valid invite persists profile fields."""
    service, _session = user_service
    outcome = service.invite_user(_invite_request())
    user = outcome.user
    assert outcome.email_sent is True
    assert user.is_active is False
    assert user.status == "invited"
    assert user.email == "new.person@company.com"
    assert user.first_name == "Jane"
    assert user.last_name == "Smith"
    assert user.phone_number == "+1 555-0100"
    assert user.bio == "Team member bio."
    assert user.management_role == "User"


def test_invite_user_duplicate(
    user_service: tuple[MarketingTeamMemberUserService, Session],
) -> None:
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


def test_create_user_email_and_role_only(
    user_service: tuple[MarketingTeamMemberUserService, Session],
) -> None:
    """POST /users payload shares the invite flow and derives names from the email."""
    service, _session = user_service
    outcome = service.invite_user(UserCreateRequest(email="Mary.Jane@Company.com", role="Admin"))
    assert outcome.user.email == "mary.jane@company.com"
    assert outcome.user.first_name == "Mary Jane"
    assert outcome.user.role == UserRole.MARKETING_TEAM_MEMBER.value
    assert outcome.user.status == "invited"


def test_invite_send_failure_reports_email_not_sent() -> None:
    """Email failures do not abort the invite but are reported."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    mailer = _FakeMailer(error=RuntimeError("boom"))
    service = MarketingTeamMemberUserService(UserRepository(session), sendgrid_client=mailer)
    outcome = service.invite_user(UserCreateRequest(email="x@company.com", role="User"))
    assert outcome.email_sent is False
    assert outcome.user.id is not None
    assert "invite_url" in mailer.calls[0]
    session.close()
