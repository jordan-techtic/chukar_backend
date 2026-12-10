"""Integration tests for marketing events (annual calendar)."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

EVENTS_URL = "/api/v1/marketing-team-member/events"

EVENT_PAYLOAD = {
    "title": "Great Prosser Balloon Rally",
    "start_date": "2023-09-01T00:00:00Z",
    "end_date": "2023-09-30T00:00:00Z",
    "description": "Annual rally coverage.",
    "campaign_code": "C3-M9-Y26",
    "cost": 1500,
    "email": "events@example.com",
}


def test_create_event_201(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.post(
        EVENTS_URL,
        json=EVENT_PAYLOAD,
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 201
    data = response.json()["data"]
    assert data["title"] == EVENT_PAYLOAD["title"]
    assert data["email"] == EVENT_PAYLOAD["email"]
    assert data["id"]


def test_list_events_200(marketing_member_client: TestClient) -> None:
    marketing_member_client.post(
        EVENTS_URL,
        json=EVENT_PAYLOAD,
        headers=marketing_member_client.member_headers,
    )
    response = marketing_member_client.get(
        f"{EVENTS_URL}?page=1&limit=10&search=Balloon",
        headers=marketing_member_client.outsider_headers,
    )
    assert response.status_code == 200
    payload = response.json()["data"]
    assert payload["total_count"] >= 1
    assert len(payload["events"]) >= 1
    assert payload["has_previous"] is False


def test_update_event_200(marketing_member_client: TestClient) -> None:
    created = marketing_member_client.post(
        EVENTS_URL,
        json=EVENT_PAYLOAD,
        headers=marketing_member_client.member_headers,
    ).json()["data"]
    response = marketing_member_client.put(
        f"{EVENTS_URL}/{created['id']}",
        json={"title": "Updated Rally"},
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 200
    assert response.json()["data"]["title"] == "Updated Rally"


def test_delete_event_204(marketing_member_client: TestClient) -> None:
    created = marketing_member_client.post(
        EVENTS_URL,
        json={**EVENT_PAYLOAD, "title": "To Delete"},
        headers=marketing_member_client.member_headers,
    ).json()["data"]
    response = marketing_member_client.delete(
        f"{EVENTS_URL}/{created['id']}",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 204


def test_event_validation_422(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.post(
        EVENTS_URL,
        json={"title": "", "start_date": "2023-01-01T00:00:00Z", "end_date": "2023-01-02T00:00:00Z"},
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 422
    assert "detail" in response.json()


def test_event_duplicate_title_date_409(marketing_member_client: TestClient) -> None:
    marketing_member_client.post(
        EVENTS_URL,
        json=EVENT_PAYLOAD,
        headers=marketing_member_client.member_headers,
    )
    dup = marketing_member_client.post(
        EVENTS_URL,
        json=EVENT_PAYLOAD,
        headers=marketing_member_client.member_headers,
    )
    assert dup.status_code == 409


def test_event_not_found_404(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.put(
        f"{EVENTS_URL}/{uuid.uuid4()}",
        json={"title": "Missing"},
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 404


def test_event_unauthenticated_401(marketing_member_client: TestClient) -> None:
    assert marketing_member_client.get(EVENTS_URL).status_code == 401


def test_event_forbidden_403(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.post(
        EVENTS_URL,
        json=EVENT_PAYLOAD,
        headers=marketing_member_client.outsider_headers,
    )
    assert response.status_code == 403