"""Integration tests for monthly calendar notes APIs (CF-310)."""

import uuid

from fastapi.testclient import TestClient

NOTES_URL = "/api/v1/marketing-team-member/notes"

_NOTE_BODY = {
    "title": "Note Title",
    "description": "Note Description",
}


def test_get_notes_200_empty(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """GET returns paginated empty list."""
    response = marketing_member_client.get(NOTES_URL, headers=member_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    data = body["data"]
    assert data["notes"] == []
    assert data["total_count"] == 0
    assert data["page"] == 1
    assert data["limit"] == 20
    assert data["has_next"] is False


def test_post_note_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """POST creates note with title and description."""
    response = marketing_member_client.post(
        NOTES_URL,
        headers=member_headers,
        json=_NOTE_BODY,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    data = body["data"]
    assert data["title"] == "Note Title"
    assert data["description"] == "Note Description"
    assert data["id"]
    assert data["author"] == "Regular U."
    assert data["date"]


def test_post_note_422_missing_title(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Missing title returns 422."""
    response = marketing_member_client.post(
        NOTES_URL,
        headers=member_headers,
        json={"description": "Only body"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "detail" in response.json()


def test_put_note_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """PUT updates note successfully."""
    created = marketing_member_client.post(
        NOTES_URL,
        headers=member_headers,
        json=_NOTE_BODY,
    )
    note_id = created.json()["data"]["id"]
    response = marketing_member_client.put(
        f"{NOTES_URL}/{note_id}",
        headers=member_headers,
        json={"title": "Updated Title", "description": "Updated body"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["title"] == "Updated Title"
    assert response.json()["data"]["description"] == "Updated body"


def test_put_note_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Unknown note id returns 404."""
    response = marketing_member_client.put(
        f"{NOTES_URL}/{uuid.uuid4()}",
        headers=member_headers,
        json={"title": "X"},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOTE_NOT_FOUND"
    assert "detail" in response.json()


def test_delete_note_204(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """DELETE removes note."""
    created = marketing_member_client.post(
        NOTES_URL,
        headers=member_headers,
        json=_NOTE_BODY,
    )
    note_id = created.json()["data"]["id"]
    response = marketing_member_client.delete(f"{NOTES_URL}/{note_id}", headers=member_headers)
    assert response.status_code == 204


def test_get_notes_search_filter(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """GET search filters notes."""
    marketing_member_client.post(
        NOTES_URL,
        headers=member_headers,
        json={"title": "Alpha", "description": "first"},
    )
    marketing_member_client.post(
        NOTES_URL,
        headers=member_headers,
        json={"title": "Beta", "description": "second"},
    )
    response = marketing_member_client.get(
        NOTES_URL,
        headers=member_headers,
        params={"search": "Alpha"},
    )
    assert response.status_code == 200
    notes = response.json()["data"]["notes"]
    assert len(notes) == 1
    assert notes[0]["title"] == "Alpha"


def test_get_notes_pagination_invalid_limit_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Invalid limit returns 422."""
    response = marketing_member_client.get(
        NOTES_URL,
        headers=member_headers,
        params={"limit": 0},
    )
    assert response.status_code == 422


def test_notes_401_unauthenticated(marketing_member_client: TestClient) -> None:
    """Requests without credentials return 401."""
    response = marketing_member_client.get(NOTES_URL)
    assert response.status_code == 401
    assert "detail" in response.json()