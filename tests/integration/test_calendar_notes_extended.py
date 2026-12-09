"""Extended calendar note tests for CF-308 validation and errors."""

import uuid

from fastapi.testclient import TestClient

NOTES = "/api/v1/marketing-team-member/calendar/notes"


def test_put_note_empty_body_returns_error(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-308: updating a note without fields is rejected."""
    created = marketing_member_client.post(
        NOTES,
        headers=member_headers,
        json={"title": "T", "content": "Body"},
    )
    note_id = created.json()["data"]["id"]
    resp = marketing_member_client.put(f"{NOTES}/{note_id}", headers=member_headers, json={})
    assert resp.status_code in (400, 422)
    assert "detail" in resp.json()


def test_post_note_422_missing_content(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-308: missing required note fields returns 422."""
    resp = marketing_member_client.post(
        NOTES,
        headers=member_headers,
        json={"title": "Only title"},
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


def test_calendar_invalid_datetime_query_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-308: invalid start_date filter returns 422."""
    resp = marketing_member_client.get(
        "/api/v1/marketing-team-member/calendar",
        headers=member_headers,
        params={"start_date": "not-iso"},
    )
    assert resp.status_code == 422
