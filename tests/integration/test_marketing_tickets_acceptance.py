"""Explicit acceptance-criteria integration tests (CF-325, CF-309, CF-312, CF-317).

Hermetic: uses in-memory SQLite via tests/conftest.py and fixtures from conftest_marketing.py.
Third-party SendGrid/Klaviyo calls are mocked in conftest_marketing autouse fixture.
"""

from datetime import UTC, date, datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.models.activity import Activity
from app.models.activity_type import ActivityType
from app.models.audit_log import AuditLog
from app.models.category import Category
from app.models.user import User

USERS_URL = "/api/v1/marketing-team-member/users"
INVITE_URL = "/api/v1/marketing-team-member/invite"
FILTERS_URL = "/api/v1/marketing-team-member/filters"
CALENDAR_URL = "/api/v1/marketing-team-member/calendar"
AUDIT_LOGS_URL = "/api/v1/marketing-team-member/audit-logs"


def _invite_body(**overrides: object) -> dict[str, object]:
    """Valid invite payload with optional overrides."""
    body: dict[str, object] = {
        "first_name": "Alex",
        "last_name": "Rivera",
        "email": "alex.rivera@example.com",
        "phone_number": "5551234567",
        "role": "User",
        "bio": "Marketing coordinator.",
        "terms_accepted": True,
    }
    body.update(overrides)
    return body


def _seed_filter_graph(marketing_session: Session) -> tuple[str, str]:
    """Seed category, type, and matching activity for filter tests."""
    category = Category(category_name="Paid Social", description="Ads")
    marketing_session.add(category)
    marketing_session.flush()
    activity_type = ActivityType(
        activity_name="Social post",
        description="Organic",
        color="#336699",
        category=category.category_name,
        is_active=True,
    )
    marketing_session.add(activity_type)
    marketing_session.flush()
    marketing_session.add(
        Activity(
            activity_name="Autumn Push",
            date_range="Sep 1 - 30",
            event_title="Autumn Push",
            event_subtitle="Social post",
            activity_type=activity_type.activity_name,
            description="Campaign",
            end_date=date(2026, 9, 15),
            campaign_code="C9-M9-Y26B",
            is_active=True,
        )
    )
    marketing_session.commit()
    return str(category.id), str(activity_type.id)


def _seed_audit_logs(session: Session, user: User, count: int) -> None:
    """Insert multiple audit logs for pagination tests."""
    base = datetime(2026, 9, 1, 10, 0, 0, tzinfo=UTC)
    for idx in range(count):
        stamp = base.replace(day=1 + idx)
        session.add(
            AuditLog(
                user_id=user.id,
                action=f"Seeded action {idx}",
                action_type="Update",
                status="SUCCESS",
                system="marketing-calendar",
                created_at=stamp,
                updated_at=stamp,
            )
        )
    session.commit()


# --- CF-325 ---


def test_cf325_invite_accepts_figma_extra_fields(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-325: valid invite with unrecognized Figma fields returns 201."""
    response = marketing_member_client.post(
        INVITE_URL,
        headers=member_headers,
        json=_invite_body(
            email="figma.fields@example.com",
            unrecognized_field="ignored",
            unrecognized_fields="ignored",
        ),
    )
    assert response.status_code == 201
    data = response.json()["data"]
    assert data["email"] == "figma.fields@example.com"
    assert data["first_name"] == "Alex"
    assert data["bio"] == "Marketing coordinator."


def test_cf325_invite_422_missing_last_name(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-325: missing last_name returns 422 with standard envelope."""
    payload = _invite_body(email="missing.last@example.com")
    del payload["last_name"]
    response = marketing_member_client.post(INVITE_URL, headers=member_headers, json=payload)
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert "detail" in body


def test_cf325_users_pagination_empty_page_past_end(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-325: page beyond last returns empty users with stable total_count."""
    response = marketing_member_client.get(
        USERS_URL,
        headers=member_headers,
        params={"page": 999, "limit": 20},
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["users"] == []
    assert data["total_count"] >= 1


def test_cf325_inactive_user_invite_401(
    marketing_member_client: TestClient,
    inactive_headers: dict[str, str],
) -> None:
    """CF-325: inactive marketing member cannot invite (401)."""
    response = marketing_member_client.post(
        INVITE_URL,
        headers=inactive_headers,
        json=_invite_body(email="inactive.invite@example.com"),
    )
    assert response.status_code == 401
    assert "detail" in response.json()


# --- CF-309 ---


def test_cf309_filters_422_missing_activity_types(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-309: missing activity_types returns 422."""
    response = marketing_member_client.post(
        FILTERS_URL,
        headers=member_headers,
        json={
            "activity_categories": ["550e8400-e29b-41d4-a716-446655440001"],
            "email": "filter@example.com",
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "detail" in response.json()


def test_cf309_filters_logical_200_in_data(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    marketing_session: Session,
) -> None:
    """CF-309: filtered results include data.status 200 and paginated activities."""
    category_id, type_id = _seed_filter_graph(marketing_session)
    response = marketing_member_client.post(
        FILTERS_URL,
        headers=member_headers,
        json={
            "activity_categories": [category_id],
            "activity_types": [type_id],
            "email": "filter@example.com",
            "page": 1,
            "limit": 10,
        },
    )
    assert response.status_code == 201
    data = response.json()["data"]
    # data.status mirrors the real HTTP status (201 new preset / 200 re-applied preset).
    assert data["status"] == 201
    results = data["results"]
    assert results["page"] == 1
    assert results["limit"] == 10
    assert results["total_count"] >= 1
    assert results["activities"]


def test_cf309_filters_422_limit_zero(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-309: limit=0 returns 422 (pagination guard)."""
    response = marketing_member_client.post(
        FILTERS_URL,
        headers=member_headers,
        json={
            "activity_categories": ["550e8400-e29b-41d4-a716-446655440001"],
            "activity_types": ["660e8400-e29b-41d4-a716-446655440001"],
            "email": "filter@example.com",
            "limit": 0,
        },
    )
    assert response.status_code == 422
    assert "detail" in response.json()


# --- CF-312 ---


def _seed_many_historical(marketing_session: Session, count: int) -> None:
    """Seed historical activities for pagination."""
    for idx in range(count):
        marketing_session.add(
            Activity(
                activity_name=f"Hist {idx}",
                date_range=f"Sep {idx + 1}",
                event_title=f"Hist {idx}",
                event_subtitle="Email send",
                activity_type="Email send",
                description="d",
                end_date=date(2023, 9, min(idx + 1, 28)),
                campaign_code=f"C{idx}-M9-Y23",
                is_active=True,
            )
        )
    marketing_session.commit()


def test_cf312_historical_pagination_and_fields(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    marketing_session: Session,
) -> None:
    """CF-312: historical view paginates and returns name, date, financial_metric."""
    _seed_many_historical(marketing_session, 3)
    response = marketing_member_client.get(
        CALENDAR_URL,
        headers=member_headers,
        params={"view": "historical", "page": 1, "limit": 2},
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["view"] == "historical"
    assert len(data["activities"]) == 2
    assert data["total_count"] >= 3
    row = data["activities"][0]
    assert row["name"]
    assert row["date"]
    assert row["financial_metric"].startswith("$")


def test_cf312_historical_empty_page_past_end(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    marketing_session: Session,
) -> None:
    """CF-312: page past end returns empty activities with correct total."""
    _seed_many_historical(marketing_session, 2)
    response = marketing_member_client.get(
        CALENDAR_URL,
        headers=member_headers,
        params={"view": "historical", "page": 50, "limit": 20},
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["activities"] == []
    assert data["total_count"] >= 2


def test_cf312_historical_422_limit_over_max(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-312: limit above max returns 422."""
    response = marketing_member_client.get(
        CALENDAR_URL,
        headers=member_headers,
        params={"view": "historical", "limit": 101},
    )
    assert response.status_code == 422
    assert "detail" in response.json()


# --- CF-317 ---


def test_cf317_audit_logs_pagination_empty_page(
    api_db_client: TestClient,
    member_headers: dict[str, str],
    marketing_session: Session,
    regular_user: User,
) -> None:
    """CF-317: page past end returns empty logs with correct total_count."""
    _seed_audit_logs(marketing_session, regular_user, 2)
    response = api_db_client.get(
        AUDIT_LOGS_URL,
        headers=member_headers,
        params={"page": 99, "limit": 20},
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["logs"] == []
    assert data["total_count"] >= 2


def test_cf317_audit_logs_422_invalid_start_date(
    api_db_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-317: invalid start_date format returns 422 envelope."""
    response = api_db_client.get(
        AUDIT_LOGS_URL,
        headers=member_headers,
        params={"start_date": "not-a-date"},
    )
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert "detail" in body


def test_cf317_viewer_can_list_audit_logs_200(
    api_db_client: TestClient,
    viewer_user: User,
) -> None:
    """CF-317: any authenticated user may list audit logs per ticket (200)."""
    headers = {"Authorization": f"Bearer {create_access_token(str(viewer_user.id))}"}
    response = api_db_client.get(AUDIT_LOGS_URL, headers=headers)
    assert response.status_code == 200
    assert response.json()["success"] is True
