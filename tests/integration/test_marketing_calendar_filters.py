"""Integration tests for advance calendar filter API (CF-309)."""

from datetime import date

from fastapi.testclient import TestClient

from app.models.activity import Activity
from app.models.activity_type import ActivityType
from app.models.category import Category

FILTERS_URL = "/api/v1/marketing-team-member/filters"


def _seed_filter_fixtures(marketing_session) -> tuple[str, str, str]:
    """Create category, activity type, and activity for filter tests."""
    category = Category(category_name="Email Campaigns", description="Email")
    marketing_session.add(category)
    marketing_session.flush()

    activity_type = ActivityType(
        activity_name="Email send",
        description="Newsletter",
        color="#FF5733",
        category=category.category_name,
        is_active=True,
    )
    marketing_session.add(activity_type)
    marketing_session.flush()

    activity = Activity(
        activity_name="September Newsletter",
        date_range="Sep 1 - 30",
        event_title="Newsletter",
        event_subtitle="Email send",
        activity_type=activity_type.activity_name,
        description="Notes",
        end_date=date(2026, 9, 30),
        campaign_code="C9-M9-Y26",
        is_active=True,
    )
    marketing_session.add(activity)
    marketing_session.commit()

    return str(category.id), str(activity_type.id), activity.activity_name


def _filter_body(category_id: str, type_id: str, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "activity_categories": [category_id],
        "activity_types": [type_id],
        "email": "user@example.com",
    }
    body.update(overrides)
    return body


def test_post_filters_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    marketing_session,
) -> None:
    """POST applies filters and returns paginated activities."""
    category_id, type_id, activity_name = _seed_filter_fixtures(marketing_session)
    response = marketing_member_client.post(
        FILTERS_URL,
        headers=member_headers,
        json=_filter_body(category_id, type_id),
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    data = body["data"]
    assert data["email"] == "user@example.com"
    assert data["status"] == 200
    results = data["results"]
    assert results["total_count"] >= 1
    assert any(row["activity_name"] == activity_name for row in results["activities"])


def test_post_filters_409_duplicate(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    marketing_session,
) -> None:
    """Duplicate filter preset returns 409."""
    category_id, type_id, _ = _seed_filter_fixtures(marketing_session)
    payload = _filter_body(category_id, type_id)
    assert marketing_member_client.post(FILTERS_URL, headers=member_headers, json=payload).status_code == 201
    dup = marketing_member_client.post(FILTERS_URL, headers=member_headers, json=payload)
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "FILTER_ALREADY_EXISTS"
    assert "detail" in dup.json()


def test_post_filters_422_missing_categories(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Missing activity_categories returns 422."""
    response = marketing_member_client.post(
        FILTERS_URL,
        headers=member_headers,
        json={
            "activity_types": ["660e8400-e29b-41d4-a716-446655440001"],
            "email": "user@example.com",
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_post_filters_422_invalid_uuid(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Invalid UUID format returns 422."""
    response = marketing_member_client.post(
        FILTERS_URL,
        headers=member_headers,
        json={
            "activity_categories": ["not-a-uuid"],
            "activity_types": ["660e8400-e29b-41d4-a716-446655440001"],
            "email": "user@example.com",
        },
    )
    assert response.status_code == 422


def test_post_filters_422_invalid_email(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Invalid email returns 422."""
    response = marketing_member_client.post(
        FILTERS_URL,
        headers=member_headers,
        json={
            "activity_categories": ["550e8400-e29b-41d4-a716-446655440001"],
            "activity_types": ["660e8400-e29b-41d4-a716-446655440001"],
            "email": "not-an-email",
        },
    )
    assert response.status_code == 422


def test_post_filters_400_unknown_category(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Unknown category id returns 400."""
    response = marketing_member_client.post(
        FILTERS_URL,
        headers=member_headers,
        json={
            "activity_categories": ["550e8400-e29b-41d4-a716-446655440099"],
            "activity_types": ["660e8400-e29b-41d4-a716-446655440001"],
            "email": "user@example.com",
        },
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_FILTER_CATEGORY_ID"


def test_post_filters_401(marketing_member_client: TestClient) -> None:
    """Unauthenticated request returns 401."""
    response = marketing_member_client.post(
        FILTERS_URL,
        json={
            "activity_categories": ["550e8400-e29b-41d4-a716-446655440001"],
            "activity_types": ["660e8400-e29b-41d4-a716-446655440001"],
            "email": "user@example.com",
        },
    )
    assert response.status_code == 401