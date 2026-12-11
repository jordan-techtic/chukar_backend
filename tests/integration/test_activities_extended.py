"""Extended activity tests covering CF-315 / CF-311 edge cases."""

import uuid

from fastapi.testclient import TestClient

ACTIVITIES = "/api/v1/marketing-team-member/activities"

_POPUP = {
    "activity_name": "Popup Act",
    "activity_type": "Blog",
    "description": "Desc",
    "end_date": "2025-06-01",
}


def test_delete_activity_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-311: DELETE unknown activity id returns 404."""
    resp = marketing_member_client.delete(
        f"{ACTIVITIES}/{uuid.uuid4()}",
        headers=member_headers,
    )
    assert resp.status_code == 404
    assert "detail" in resp.json()


def test_post_activity_422_long_event_title(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-315: event_title over 100 characters returns 422."""
    resp = marketing_member_client.post(
        ACTIVITIES,
        headers=member_headers,
        json={**_POPUP, "event_title": "x" * 101},
    )
    assert resp.status_code == 422


def test_post_activity_422_long_description(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-315: description over 500 characters returns 422."""
    resp = marketing_member_client.post(
        ACTIVITIES,
        headers=member_headers,
        json={**_POPUP, "description": "d" * 501},
    )
    assert resp.status_code == 422


def test_post_activity_error_envelope_401(marketing_member_client: TestClient) -> None:
    """CF-315: unauthenticated POST returns 401 with detail."""
    resp = marketing_member_client.post(ACTIVITIES, json=_POPUP)
    assert resp.status_code == 401
    assert "detail" in resp.json()
