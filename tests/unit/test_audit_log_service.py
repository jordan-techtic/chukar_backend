"""Unit tests for audit log service."""

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import hash_password
from app.db.session import get_engine
from app.models.user import User, UserRole
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.user_repository import UserRepository
from app.schemas.audit_log import AuditLogListQuery
from app.services.audit_log_service import AuditLogService


@pytest.fixture
def audit_service(marketing_tables) -> tuple[AuditLogService, Session]:
    """Audit log service with in-memory database."""
    session_factory = sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)
    session = session_factory()
    service = AuditLogService(AuditLogRepository(session), UserRepository(session))
    try:
        yield service, session
    finally:
        session.close()


def test_list_query_rejects_invalid_range() -> None:
    """Date range validator rejects end before start."""
    with pytest.raises(ValidationError):
        AuditLogListQuery(start_date="2026-09-30", end_date="2026-09-01", page=1, limit=20)


def test_record_and_list_resolves_user_display(
    audit_service: tuple[AuditLogService, Session],
) -> None:
    """Recorded logs appear in list with user display name."""
    service, session = audit_service
    user = User(
        email="amy@example.com",
        first_name="Amy",
        last_name="Morse",
        hashed_password=hash_password("pass"),
        role=UserRole.MARKETING_TEAM_MEMBER.value,
        is_active=True,
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    service.record(
        user_id=user.id,
        action="Updated event",
        action_type="Update",
    )

    rows, total = service.list_audit_logs(AuditLogListQuery(page=1, limit=20))
    assert total == 1
    assert rows[0].user == "Amy Morse"
    assert rows[0].action_type == "Update"
    assert rows[0].status == "SUCCESS"


def test_record_safe_swallows_persistence_errors(
    audit_service: tuple[AuditLogService, Session],
    mocker,
) -> None:
    """record_safe does not propagate repository failures."""
    service, _session = audit_service
    mocker.patch.object(
        service._audit_logs,
        "create",
        side_effect=RuntimeError("db down"),
    )
    service.record_safe(user_id=None, action="fail", action_type="Create")