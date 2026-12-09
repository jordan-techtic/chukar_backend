"""Integration tests for unified calendar and notes APIs."""

import uuid

from fastapi.testclient import TestClient

CALENDAR_URL = "/api/v1/marketing-team-member/calendar"
NOTES_URL = "/api/v1/marketing-team-member/calendar/notes"

_NOTE_BODY = {
    "title": "Campaign reminder",
    "content": "Finalize Halloween assets by Sept 20.",
}


def test_get_calendar_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """GET calendar returns paginated feed."""
    response = marketing_member_client.get(CALENDAR_URL, headers=member_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total_count"] == 0
    assert data["events"] == []


def test_post_note_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """POST creates note with 201."""
    response = marketing_member_client.post(NOTES_URL, headers=member_headers, json=_NOTE_BODY)
    assert response.status_code == 201
    assert response.json()["data"]["title"] == "Campaign reminder"


def test_post_note_422_empty_title(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Empty title returns 422."""
    response = marketing_member_client.post(
        NOTES_URL,
        headers=member_headers,
        json={**_NOTE_BODY, "title": ""},
    )
    assert response.status_code == 422


def test_post_note_409_duplicate(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Duplicate note title returns 409."""
    first = marketing_member_client.post(NOTES_URL, headers=member_headers, json=_NOTE_BODY)
    assert first.status_code == 201
    second = marketing_member_client.post(NOTES_URL, headers=member_headers, json=_NOTE_BODY)
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "NOTE_TITLE_EXISTS"


def test_put_note_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """PUT updates note."""
    created = marketing_member_client.post(NOTES_URL, headers=member_headers, json=_NOTE_BODY)
    note_id = created.json()["data"]["id"]
    response = marketing_member_client.put(
        f"{NOTES_URL}/{note_id}",
        headers=member_headers,
        json={"title": "Updated", "content": "New content"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["title"] == "Updated"


def test_put_note_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """PUT unknown note returns 404."""
    response = marketing_member_client.put(
        f"{NOTES_URL}/{uuid.uuid4()}",
        headers=member_headers,
        json={"title": "X", "content": "Y"},
    )
    assert response.status_code == 404


def test_delete_note_204(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """DELETE returns 204."""
    created = marketing_member_client.post(NOTES_URL, headers=member_headers, json=_NOTE_BODY)
    note_id = created.json()["data"]["id"]
    response = marketing_member_client.delete(f"{NOTES_URL}/{note_id}", headers=member_headers)
    assert response.status_code == 204


def test_delete_note_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """DELETE unknown note returns 404."""
    response = marketing_member_client.delete(
        f"{NOTES_URL}/{uuid.uuid4()}",
        headers=member_headers,
    )
    assert response.status_code == 404


def test_get_calendar_includes_note(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Created notes appear in calendar feed."""
    marketing_member_client.post(NOTES_URL, headers=member_headers, json=_NOTE_BODY)
    response = marketing_member_client.get(CALENDAR_URL, headers=member_headers)
    assert response.status_code == 200
    assert response.json()["data"]["total_count"] == 1
    assert response.json()["data"]["events"][0]["item_type"] == "note"


def test_calendar_401(marketing_member_client: TestClient) -> None:
    """Unauthenticated GET calendar returns 401."""
    assert marketing_member_client.get(CALENDAR_URL).status_code == 401