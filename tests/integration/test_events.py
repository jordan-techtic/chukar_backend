"""Integration tests for week calendar event APIs."""

import uuid

from fastapi.testclient import TestClient

from app.core.security import create_access_token

EVENTS_URL = "/api/v1/marketing-team-member/events"

_CREATE_BODY = {
    "title": "Great Prosser Balloon Rally",
    "start_date": "2023-09-01T00:00:00Z",
    "end_date": "2023-09-01T23:59:59Z",
    "description": "Annual hot air balloon festival",
}


def test_get_events_200_empty(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """GET returns paginated empty list."""
    response = marketing_member_client.get(EVENTS_URL, headers=member_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["events"] == []
    assert body["data"]["total_count"] == 0
    assert body["data"]["page"] == 1
    assert body["data"]["limit"] == 20


def test_post_event_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """POST creates event with 201."""
    response = marketing_member_client.post(
        EVENTS_URL,
        headers=member_headers,
        json=_CREATE_BODY,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert body["data"]["id"]


def test_post_event_422_invalid_datetime(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Invalid datetime returns 422."""
    response = marketing_member_client.post(
        EVENTS_URL,
        headers=member_headers,
        json={**_CREATE_BODY, "start_date": "not-a-date"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_post_event_422_empty_title(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Empty title returns 422."""
    response = marketing_member_client.post(
        EVENTS_URL,
        headers=member_headers,
        json={**_CREATE_BODY, "title": ""},
    )
    assert response.status_code == 422


def test_post_event_409_duplicate(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Duplicate title returns 409."""
    first = marketing_member_client.post(EVENTS_URL, headers=member_headers, json=_CREATE_BODY)
    assert first.status_code == 201
    second = marketing_member_client.post(EVENTS_URL, headers=member_headers, json=_CREATE_BODY)
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "EVENT_TITLE_EXISTS"


def test_put_event_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """PUT updates event."""
    created = marketing_member_client.post(
        EVENTS_URL,
        headers=member_headers,
        json=_CREATE_BODY,
    )
    event_id = created.json()["data"]["id"]
    response = marketing_member_client.put(
        f"{EVENTS_URL}/{event_id}",
        headers=member_headers,
        json={"title": "Campaign Kickoff Prep"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["id"] == event_id


def test_put_event_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """PUT unknown id returns 404."""
    response = marketing_member_client.put(
        f"{EVENTS_URL}/{uuid.uuid4()}",
        headers=member_headers,
        json={"title": "Missing"},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "EVENT_NOT_FOUND"


def test_delete_event_204(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """DELETE returns 204."""
    created = marketing_member_client.post(
        EVENTS_URL,
        headers=member_headers,
        json=_CREATE_BODY,
    )
    event_id = created.json()["data"]["id"]
    response = marketing_member_client.delete(
        f"{EVENTS_URL}/{event_id}",
        headers=member_headers,
    )
    assert response.status_code == 204
    assert response.content == b""


def test_delete_event_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """DELETE unknown id returns 404."""
    response = marketing_member_client.delete(
        f"{EVENTS_URL}/{uuid.uuid4()}",
        headers=member_headers,
    )
    assert response.status_code == 404


def test_get_events_401(marketing_member_client: TestClient) -> None:
    """Unauthenticated GET returns 401."""
    assert marketing_member_client.get(EVENTS_URL).status_code == 401


def test_post_event_403_wrong_role(
    marketing_member_client: TestClient,
    other_user,
) -> None:
    """Wrong role returns 403."""
    headers = {"Authorization": f"Bearer {create_access_token(str(other_user.id))}"}
    response = marketing_member_client.post(EVENTS_URL, headers=headers, json=_CREATE_BODY)
    assert response.status_code == 403


def test_get_events_422_invalid_limit(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Invalid limit returns 422."""
    response = marketing_member_client.get(
        f"{EVENTS_URL}?limit=101",
        headers=member_headers,
    )
    assert response.status_code == 422


def test_get_events_filter_and_pagination(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Date filter and pagination metadata are returned."""
    for title, start, end in [
        ("A", "2023-09-01T00:00:00Z", "2023-09-01T12:00:00Z"),
        ("B", "2023-09-05T00:00:00Z", "2023-09-05T12:00:00Z"),
        ("C", "2023-10-01T00:00:00Z", "2023-10-01T12:00:00Z"),
    ]:
        resp = marketing_member_client.post(
            EVENTS_URL,
            headers=member_headers,
            json={
                "title": title,
                "start_date": start,
                "end_date": end,
                "description": "d",
            },
        )
        assert resp.status_code == 201

    response = marketing_member_client.get(
        EVENTS_URL,
        headers=member_headers,
        params={
            "start_date": "2023-09-01T00:00:00Z",
            "end_date": "2023-09-07T23:59:59Z",
            "page": 1,
            "limit": 1,
        },
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total_count"] == 2
    assert len(data["events"]) == 1
    assert data["has_next"] is True

    page_two = marketing_member_client.get(
        EVENTS_URL,
        headers=member_headers,
        params={
            "start_date": "2023-09-01T00:00:00Z",
            "end_date": "2023-09-07T23:59:59Z",
            "page": 2,
            "limit": 1,
        },
    )
    assert len(page_two.json()["data"]["events"]) == 1