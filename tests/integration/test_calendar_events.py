"""Integration tests for week-calendar events and calendar notes."""

import uuid

from fastapi.testclient import TestClient

from app.main import create_app

_EVENT = {
    "title": "Great Prosser Balloon Rally",
    "start_date": "2023-09-01T00:00:00Z",
    "end_date": "2023-09-01T23:59:59Z",
    "description": "Annual hot air balloon festival",
}


def test_list_events_returns_200(marketing_member_client: TestClient) -> None:
    """GET /events returns paginated list."""
    marketing_member_client.post(
        "/api/v1/marketing-team-member/events",
        headers=marketing_member_client.member_headers,
        json=_EVENT,
    )
    response = marketing_member_client.get(
        "/api/v1/marketing-team-member/events?page=1&limit=10",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total_count"] >= 1
    assert "has_next" in data


def test_create_event_returns_201(marketing_member_client: TestClient) -> None:
    """POST /events creates event."""
    response = marketing_member_client.post(
        "/api/v1/marketing-team-member/events",
        headers=marketing_member_client.member_headers,
        json={
            **_EVENT,
            "title": "Campaign Kickoff Prep",
        },
    )
    assert response.status_code == 201
    assert response.json()["data"]["id"]


def test_create_event_duplicate_409(marketing_member_client: TestClient) -> None:
    """Duplicate title/start returns 409."""
    first = marketing_member_client.post(
        "/api/v1/marketing-team-member/events",
        headers=marketing_member_client.member_headers,
        json=_EVENT,
    )
    assert first.status_code == 201
    second = marketing_member_client.post(
        "/api/v1/marketing-team-member/events",
        headers=marketing_member_client.member_headers,
        json=_EVENT,
    )
    assert second.status_code == 409


def test_update_event_returns_200(marketing_member_client: TestClient) -> None:
    """PUT updates event."""
    created = marketing_member_client.post(
        "/api/v1/marketing-team-member/events",
        headers=marketing_member_client.member_headers,
        json={**_EVENT, "title": "Budget Reallocation"},
    )
    event_id = created.json()["data"]["id"]
    response = marketing_member_client.put(
        f"/api/v1/marketing-team-member/events/{event_id}",
        headers=marketing_member_client.member_headers,
        json={"title": "Budget Reallocation Updated"},
    )
    assert response.status_code == 200


def test_delete_event_returns_204(marketing_member_client: TestClient) -> None:
    """DELETE soft-deletes event."""
    created = marketing_member_client.post(
        "/api/v1/marketing-team-member/events",
        headers=marketing_member_client.member_headers,
        json={**_EVENT, "title": "Temp Event"},
    )
    event_id = created.json()["data"]["id"]
    response = marketing_member_client.delete(
        f"/api/v1/marketing-team-member/events/{event_id}",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 204


def test_event_not_found_404(marketing_member_client: TestClient) -> None:
    """Missing event returns 404."""
    response = marketing_member_client.put(
        f"/api/v1/marketing-team-member/events/{uuid.uuid4()}",
        headers=marketing_member_client.member_headers,
        json={"title": "Missing"},
    )
    assert response.status_code == 404


def test_calendar_get_with_search(marketing_member_client: TestClient) -> None:
    """GET /calendar supports search filter."""
    marketing_member_client.post(
        "/api/v1/marketing-team-member/events",
        headers=marketing_member_client.member_headers,
        json={**_EVENT, "title": "Balloon Rally Search"},
    )
    response = marketing_member_client.get(
        "/api/v1/marketing-team-member/calendar?search=Balloon",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 200
    titles = [item["title"] for item in response.json()["data"]["events"]]
    assert "Balloon Rally Search" in titles


def test_note_crud(marketing_member_client: TestClient) -> None:
    """Notes create, update, delete."""
    create = marketing_member_client.post(
        "/api/v1/marketing-team-member/calendar/notes",
        headers=marketing_member_client.member_headers,
        json={
            "title": "Halloween deadline",
            "content": "Assets due to print vendor by Sept 22.",
        },
    )
    assert create.status_code == 201
    note_id = create.json()["data"]["id"]
    update = marketing_member_client.put(
        f"/api/v1/marketing-team-member/calendar/notes/{note_id}",
        headers=marketing_member_client.member_headers,
        json={"content": "Updated content for note."},
    )
    assert update.status_code == 200
    delete = marketing_member_client.delete(
        f"/api/v1/marketing-team-member/calendar/notes/{note_id}",
        headers=marketing_member_client.member_headers,
    )
    assert delete.status_code == 204


def test_note_duplicate_title_409(marketing_member_client: TestClient) -> None:
    """Duplicate note title returns 409."""
    payload = {"title": "Unique note", "content": "Body"}
    assert (
        marketing_member_client.post(
            "/api/v1/marketing-team-member/calendar/notes",
            headers=marketing_member_client.member_headers,
            json=payload,
        ).status_code
        == 201
    )
    dup = marketing_member_client.post(
        "/api/v1/marketing-team-member/calendar/notes",
        headers=marketing_member_client.member_headers,
        json=payload,
    )
    assert dup.status_code == 409


def test_unauthenticated_calendar_401() -> None:
    """Missing token returns 401."""
    with TestClient(create_app()) as client:
        response = client.get("/api/v1/marketing-team-member/calendar")
    assert response.status_code == 401