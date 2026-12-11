"""Integration tests for marketing activity APIs."""

from fastapi.testclient import TestClient

from app.core.security import create_access_token

ACTIVITIES_URL = "/api/v1/marketing-team-member/activities"

_VALID_BODY = {
    "activity_name": "Activity Name",
    "activity_type": "Offers and Campaigns",
    "description": "Describe key objectives, milestones and channels...",
    "end_date": "2023-12-31",
    "full_name": "Jane Doe",
}


def test_post_activity_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """POST creates activity with 201."""
    response = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json=_VALID_BODY,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert body["data"]["activity_name"] == "Activity Name"
    assert body["data"]["activity_type"] == "Offers and Campaigns"
    assert body["data"]["end_date"] == "2023-12-31"
    assert body["data"]["id"]


def test_post_activity_422_empty_name(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Empty activity_name returns 422."""
    response = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json={**_VALID_BODY, "activity_name": ""},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_post_activity_422_description(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Empty description returns 422."""
    response = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json={**_VALID_BODY, "description": ""},
    )
    assert response.status_code == 422


def test_post_activity_422_long_name(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """activity_name over 100 chars returns 422."""
    response = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json={**_VALID_BODY, "activity_name": "x" * 121},
    )
    assert response.status_code == 422


def test_post_activity_400_invalid_type(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Invalid activity_type returns 400."""
    response = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json={**_VALID_BODY, "activity_type": "NotAllowed"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_ACTIVITY_TYPE"


def test_post_activity_400_invalid_end_date(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Invalid end_date format returns 400."""
    response = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json={**_VALID_BODY, "end_date": "31-12-2023"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_END_DATE"


def test_post_activity_409_duplicate_title(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Duplicate event_title on same end date returns 409."""
    first = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json={
            **_VALID_BODY,
            "event_title": "Shared Title",
            "activity_name": "First",
        },
    )
    assert first.status_code == 201

    second = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json={
            **_VALID_BODY,
            "event_title": "Shared Title",
            "activity_name": "Second",
            "end_date": "2023-12-31",
        },
    )
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "ACTIVITY_ALREADY_EXISTS"


def test_post_activity_409_duplicate_name_same_timeframe(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Duplicate activity_name and end_date returns 409."""
    payload = {**_VALID_BODY, "activity_name": "Unique Combo", "end_date": "2024-01-15"}
    first = marketing_member_client.post(ACTIVITIES_URL, headers=member_headers, json=payload)
    assert first.status_code == 201

    second = marketing_member_client.post(ACTIVITIES_URL, headers=member_headers, json=payload)
    assert second.status_code == 409


def test_post_activity_401(marketing_member_client: TestClient) -> None:
    """Unauthenticated request returns 401."""
    response = marketing_member_client.post(ACTIVITIES_URL, json=_VALID_BODY)
    assert response.status_code == 401


def test_post_activity_403_wrong_role(
    marketing_member_client: TestClient,
    other_user,
) -> None:
    """Non marketing role returns 403."""
    headers = {"Authorization": f"Bearer {create_access_token(str(other_user.id))}"}
    response = marketing_member_client.post(ACTIVITIES_URL, headers=headers, json=_VALID_BODY)
    assert response.status_code == 403


_CALENDAR_BODY = {
    "name": "Great Prosser Balloon Rally",
    "date_range": "Sep 1 - 30",
    "description": "A fun balloon rally event.",
}


def test_get_activities_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """GET returns paginated activities."""
    marketing_member_client.post(ACTIVITIES_URL, headers=member_headers, json=_CALENDAR_BODY)
    response = marketing_member_client.get(ACTIVITIES_URL, headers=member_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total_count"] == 1
    assert data["activities"][0]["name"] == "Great Prosser Balloon Rally"
    assert data["items"][0]["date_range"] == "Sep 1 - 30"


def test_post_calendar_activity_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """POST calendar contract returns 201."""
    response = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json=_CALENDAR_BODY,
    )
    assert response.status_code == 201
    assert response.json()["data"]["name"] == "Great Prosser Balloon Rally"


def test_post_calendar_activity_409_duplicate_name(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Duplicate calendar activity name returns 409."""
    first = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json=_CALENDAR_BODY,
    )
    assert first.status_code == 201
    second = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json={**_CALENDAR_BODY, "date_range": "Sep 14 - 30"},
    )
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "ACTIVITY_NAME_EXISTS"


def test_put_activity_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """PUT updates calendar activity."""
    created = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json=_CALENDAR_BODY,
    )
    activity_id = created.json()["data"]["id"]
    response = marketing_member_client.put(
        f"{ACTIVITIES_URL}/{activity_id}",
        headers=member_headers,
        json={
            "name": "Campaign Kickoff Prep",
            "date_range": "Sep 1 - 13",
            "description": "Updated",
        },
    )
    assert response.status_code == 200
    assert response.json()["data"]["name"] == "Campaign Kickoff Prep"


def test_put_activity_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """PUT missing activity returns 404."""
    import uuid

    response = marketing_member_client.put(
        f"{ACTIVITIES_URL}/{uuid.uuid4()}",
        headers=member_headers,
        json={"name": "X", "date_range": "Sep 1 - 30"},
    )
    assert response.status_code == 404


def test_delete_activity_204(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """DELETE returns 204."""
    created = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json=_CALENDAR_BODY,
    )
    activity_id = created.json()["data"]["id"]
    response = marketing_member_client.delete(
        f"{ACTIVITIES_URL}/{activity_id}",
        headers=member_headers,
    )
    assert response.status_code == 204


def test_get_activities_search(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """GET search filters activities."""
    marketing_member_client.post(ACTIVITIES_URL, headers=member_headers, json=_CALENDAR_BODY)
    marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json={
            "name": "Budget Reallocation",
            "date_range": "Sep 14 - 30",
            "description": "Finance",
        },
    )
    response = marketing_member_client.get(
        ACTIVITIES_URL,
        headers=member_headers,
        params={"search": "Budget"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["total_count"] == 1


def test_get_activities_401(marketing_member_client: TestClient) -> None:
    """Unauthenticated GET returns 401."""
    assert marketing_member_client.get(ACTIVITIES_URL).status_code == 401