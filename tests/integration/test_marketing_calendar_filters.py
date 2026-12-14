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
    assert data["status"] == 201
    assert data["created"] is True
    results = data["results"]
    assert results["total_count"] >= 1
    assert any(row["activity_name"] == activity_name for row in results["activities"])


def test_post_filters_reapply_returns_200_not_409(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    marketing_session,
) -> None:
    """Regression (CF-309): re-applying a saved preset returns 200 with results, not 409."""
    category_id, type_id, activity_name = _seed_filter_fixtures(marketing_session)
    payload = _filter_body(category_id, type_id)
    first = marketing_member_client.post(FILTERS_URL, headers=member_headers, json=payload)
    assert first.status_code == 201
    again = marketing_member_client.post(FILTERS_URL, headers=member_headers, json=payload)
    assert again.status_code == 200
    data = again.json()["data"]
    assert data["id"] == first.json()["data"]["id"]
    assert data["status"] == 200
    assert data["created"] is False
    assert any(row["activity_name"] == activity_name for row in data["results"]["activities"])


def test_post_filters_page_two_does_not_conflict(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    marketing_session,
) -> None:
    """Regression (CF-309): asking for page 2 of the same filter is not a duplicate."""
    category_id, type_id, _ = _seed_filter_fixtures(marketing_session)
    first = marketing_member_client.post(
        FILTERS_URL, headers=member_headers, json=_filter_body(category_id, type_id)
    )
    assert first.status_code == 201
    page_two = marketing_member_client.post(
        FILTERS_URL,
        headers=member_headers,
        json=_filter_body(category_id, type_id, page=2, limit=1),
    )
    assert page_two.status_code == 200
    results = page_two.json()["data"]["results"]
    assert results["page"] == 2
    assert results["activities"] == []
    listed = marketing_member_client.get(FILTERS_URL, headers=member_headers).json()["data"]
    assert listed["total_count"] == 1


def test_post_filters_409_duplicate_ids_in_request(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    marketing_session,
) -> None:
    """Duplicate criteria within one request body returns 409 with the error envelope."""
    category_id, type_id, _ = _seed_filter_fixtures(marketing_session)
    dup = marketing_member_client.post(
        FILTERS_URL,
        headers=member_headers,
        json=_filter_body(category_id, type_id, activity_types=[type_id, type_id]),
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "DUPLICATE_FILTER_CRITERIA"
    assert "detail" in dup.json()


def test_filter_presets_list_results_and_delete(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    marketing_session,
) -> None:
    """GET lists presets, GET /{id}/results paginates, DELETE removes (then 404)."""
    category_id, type_id, activity_name = _seed_filter_fixtures(marketing_session)
    created = marketing_member_client.post(
        FILTERS_URL, headers=member_headers, json=_filter_body(category_id, type_id)
    ).json()["data"]
    filter_id = created["id"]

    listed = marketing_member_client.get(FILTERS_URL, headers=member_headers)
    assert listed.status_code == 200
    presets = listed.json()["data"]["filters"]
    assert [item["id"] for item in presets] == [filter_id]
    assert presets[0]["activity_categories"] == [category_id]
    assert presets[0]["activity_types"] == [type_id]

    results = marketing_member_client.get(
        f"{FILTERS_URL}/{filter_id}/results",
        headers=member_headers,
        params={"page": 1, "limit": 5},
    )
    assert results.status_code == 200
    body = results.json()["data"]
    assert body["results"]["limit"] == 5
    assert any(row["activity_name"] == activity_name for row in body["results"]["activities"])

    deleted = marketing_member_client.delete(f"{FILTERS_URL}/{filter_id}", headers=member_headers)
    assert deleted.status_code == 204
    missing = marketing_member_client.get(
        f"{FILTERS_URL}/{filter_id}/results", headers=member_headers
    )
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "FILTER_NOT_FOUND"
    # Same combination can be saved again after deletion.
    again = marketing_member_client.post(
        FILTERS_URL, headers=member_headers, json=_filter_body(category_id, type_id)
    )
    assert again.status_code == 201


def test_filter_preset_of_other_user_is_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    admin_headers: dict[str, str],
    marketing_session,
) -> None:
    """Presets are per-user: another user cannot read or delete them."""
    category_id, type_id, _ = _seed_filter_fixtures(marketing_session)
    filter_id = marketing_member_client.post(
        FILTERS_URL, headers=member_headers, json=_filter_body(category_id, type_id)
    ).json()["data"]["id"]
    assert (
        marketing_member_client.get(
            f"{FILTERS_URL}/{filter_id}/results", headers=admin_headers
        ).status_code
        == 404
    )
    assert (
        marketing_member_client.delete(f"{FILTERS_URL}/{filter_id}", headers=admin_headers)
        .status_code
        == 404
    )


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