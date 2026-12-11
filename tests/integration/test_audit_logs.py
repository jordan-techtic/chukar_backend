"""Integration tests for marketing team member audit logs (CF-317)."""

from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.user import User

AUDIT_LOGS_URL = "/api/v1/marketing-team-member/audit-logs"
ACTIVITIES_URL = "/api/v1/marketing-team-member/activities"


def _seed_log(
    session: Session,
    *,
    user: User | None,
    action: str,
    action_type: str = "Update",
    status: str = "SUCCESS",
    system: str = "marketing-calendar",
    created_at: datetime | None = None,
) -> AuditLog:
    """Insert an audit log row for list/filter tests."""
    entry = AuditLog(
        user_id=user.id if user else None,
        action=action,
        action_type=action_type,
        status=status,
        system=system,
    )
    if created_at is not None:
        entry.created_at = created_at
        entry.updated_at = created_at
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return entry


def test_get_audit_logs_200_structure(
    api_db_client: TestClient,
    member_headers: dict[str, str],
    marketing_session: Session,
    regular_user: User,
) -> None:
    """GET returns paginated logs with required fields."""
    _seed_log(
        marketing_session,
        user=regular_user,
        action="Created campaign",
        action_type="Create",
    )

    response = api_db_client.get(AUDIT_LOGS_URL, headers=member_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    data = body["data"]
    assert data["page"] == 1
    assert data["limit"] == 20
    assert data["total_count"] >= 1
    assert data["total"] == data["total_count"]
    assert "has_next" in data
    assert "has_previous" in data
    row = data["logs"][0]
    assert row["timestamp"]
    assert row["action"] == "Created campaign"
    assert row["action_type"] == "Create"
    assert row["user"] == "Regular User"
    assert row["status"] == "SUCCESS"
    assert row["system"] == "marketing-calendar"
    assert data["items"] == data["logs"]


def test_get_audit_logs_pagination(
    api_db_client: TestClient,
    member_headers: dict[str, str],
    marketing_session: Session,
    regular_user: User,
) -> None:
    """Pagination returns the requested page size and total."""
    base = datetime(2026, 9, 10, 12, 0, 0, tzinfo=UTC)
    for offset in range(3):
        _seed_log(
            marketing_session,
            user=regular_user,
            action=f"Action {offset}",
            created_at=base.replace(day=10 + offset),
        )

    response = api_db_client.get(
        AUDIT_LOGS_URL,
        headers=member_headers,
        params={"page": 1, "limit": 2},
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert len(data["logs"]) == 2
    assert data["total_count"] >= 3
    assert data["total_pages"] >= 2
    assert data["has_next"] is True


def test_get_audit_logs_date_range_filter(
    api_db_client: TestClient,
    member_headers: dict[str, str],
    marketing_session: Session,
    regular_user: User,
) -> None:
    """Date range filter limits returned rows."""
    _seed_log(
        marketing_session,
        user=regular_user,
        action="In range",
        created_at=datetime(2026, 9, 15, 10, 0, 0, tzinfo=UTC),
    )
    _seed_log(
        marketing_session,
        user=regular_user,
        action="Out of range",
        created_at=datetime(2026, 10, 1, 10, 0, 0, tzinfo=UTC),
    )

    response = api_db_client.get(
        AUDIT_LOGS_URL,
        headers=member_headers,
        params={"start_date": "2026-09-01", "end_date": "2026-09-30"},
    )
    assert response.status_code == 200
    actions = [row["action"] for row in response.json()["data"]["logs"]]
    assert "In range" in actions
    assert "Out of range" not in actions


def test_get_audit_logs_422_invalid_date_range(
    api_db_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """end_date before start_date returns 422."""
    response = api_db_client.get(
        AUDIT_LOGS_URL,
        headers=member_headers,
        params={"start_date": "2026-09-30", "end_date": "2026-09-01"},
    )
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert "detail" in body


def test_get_audit_logs_422_invalid_limit(
    api_db_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """limit above max returns 422."""
    response = api_db_client.get(
        AUDIT_LOGS_URL,
        headers=member_headers,
        params={"limit": 101},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_get_audit_logs_401(api_db_client: TestClient) -> None:
    """Unauthenticated request returns 401."""
    response = api_db_client.get(AUDIT_LOGS_URL)
    assert response.status_code == 401
    assert "detail" in response.json()


def test_post_activity_creates_audit_log(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Creating an activity records an audit log entry."""
    create = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json={
            "activity_name": "Audit Trail Activity",
            "activity_type": "Offers and Campaigns",
            "description": "Describe key objectives, milestones and channels...",
            "end_date": "2023-12-31",
            "full_name": "Jane Doe",
        },
    )
    assert create.status_code == 201

    listing = marketing_member_client.get(AUDIT_LOGS_URL, headers=member_headers)
    assert listing.status_code == 200
    actions = [row["action"] for row in listing.json()["data"]["logs"]]
    assert any("Audit Trail Activity" in action for action in actions)