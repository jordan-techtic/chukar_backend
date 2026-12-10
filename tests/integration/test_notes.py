"""Integration tests for marketing calendar notes APIs (CF-310)."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

NOTES_URL = "/api/v1/marketing-team-member/notes"


def test_create_note_201(marketing_member_client: TestClient) -> None:
    """POST creates note with title and description."""
    response = marketing_member_client.post(
        NOTES_URL,
        json={"title": "Note Title", "description": "Note Description"},
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    data = body["data"]
    assert data["title"] == "Note Title"
    assert data["description"] == "Note Description"
    assert data["author"]
    assert data["date"]
    assert data["id"]


def test_create_without_title_422(marketing_member_client: TestClient) -> None:
    """Missing title returns 422."""
    response = marketing_member_client.post(
        NOTES_URL,
        json={"title": "", "description": "Body"},
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 422
    assert "detail" in response.json()


def test_list_notes_200_with_pagination(marketing_member_client: TestClient) -> None:
    """GET returns paginated notes including search."""
    create = marketing_member_client.post(
        NOTES_URL,
        json={"title": "Halloween deadline", "description": "Assets due soon."},
        headers=marketing_member_client.member_headers,
    )
    assert create.status_code == 201

    listed = marketing_member_client.get(
        f"{NOTES_URL}?page=1&limit=10&search=Halloween",
        headers=marketing_member_client.member_headers,
    )
    assert listed.status_code == 200
    payload = listed.json()
    assert payload["success"] is True
    data = payload["data"]
    assert data["total_count"] >= 1
    assert len(data["notes"]) >= 1
    assert data["has_previous"] is False
    assert "items" in data


def test_update_unknown_404(marketing_member_client: TestClient) -> None:
    """PUT with invalid id returns 404."""
    response = marketing_member_client.put(
        f"{NOTES_URL}/{uuid.uuid4()}",
        json={"title": "Updated"},
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 404
    assert "detail" in response.json()


def test_update_and_delete_note(marketing_member_client: TestClient) -> None:
    """PUT updates note; DELETE returns 204."""
    created = marketing_member_client.post(
        NOTES_URL,
        json={"title": "Original", "description": "Original body"},
        headers=marketing_member_client.member_headers,
    ).json()["data"]
    note_id = created["id"]

    updated = marketing_member_client.put(
        f"{NOTES_URL}/{note_id}",
        json={"description": "Updated body"},
        headers=marketing_member_client.member_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["description"] == "Updated body"

    deleted = marketing_member_client.delete(
        f"{NOTES_URL}/{note_id}",
        headers=marketing_member_client.member_headers,
    )
    assert deleted.status_code == 204
    assert deleted.content == b""


def test_unauthenticated_401(marketing_member_client: TestClient) -> None:
    """Requests without token return 401."""
    response = marketing_member_client.get(NOTES_URL)
    assert response.status_code == 401
    assert "detail" in response.json()


def test_viewer_can_access_notes(marketing_member_client: TestClient) -> None:
    """Any authenticated user can list notes."""
    response = marketing_member_client.get(
        NOTES_URL,
        headers=marketing_member_client.outsider_headers,
    )
    assert response.status_code == 200