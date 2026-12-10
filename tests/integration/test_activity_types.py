"""Integration tests for marketing activity type catalog APIs (CF-319)."""

from __future__ import annotations

from fastapi.testclient import TestClient

ACTIVITY_TYPES_URL = "/api/v1/marketing-team-member/activity-types"


def test_create_activity_type_201(marketing_member_client: TestClient) -> None:
    """POST creates activity type with 201 and expected payload."""
    response = marketing_member_client.post(
        ACTIVITY_TYPES_URL,
        json={
            "activity_name": "Email Campaign",
            "description": "Monthly newsletter to subscribers.",
            "email_subject_or_audience_notes": "Audience: Subscribers",
            "color": "#FF5733",
            "category": "Email",
            "unrecognized_hex_input": "ignored",
        },
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert body["message"] == "Activity type created successfully."
    data = body["data"]
    assert data["activity_name"] == "Email Campaign"
    assert data["name"] == "Email Campaign"
    assert data["color"] == "#FF5733"
    assert data["id"]


def test_missing_activity_name_422(marketing_member_client: TestClient) -> None:
    """Empty activity_name returns 422 validation detail."""
    response = marketing_member_client.post(
        ACTIVITY_TYPES_URL,
        json={"activity_name": "", "color": "#FF5733"},
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 422
    assert "detail" in response.json()


def test_invalid_hex_color_422(marketing_member_client: TestClient) -> None:
    """Invalid color returns 422."""
    response = marketing_member_client.post(
        ACTIVITY_TYPES_URL,
        json={"activity_name": "Bad Color", "color": "not-a-color"},
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 422
    assert "detail" in response.json()


def test_duplicate_name_409(marketing_member_client: TestClient) -> None:
    """Duplicate activity_name returns 409."""
    payload = {"activity_name": "Unique Type", "color": "#112233"}
    first = marketing_member_client.post(
        ACTIVITY_TYPES_URL,
        json=payload,
        headers=marketing_member_client.member_headers,
    )
    assert first.status_code == 201
    second = marketing_member_client.post(
        ACTIVITY_TYPES_URL,
        json=payload,
        headers=marketing_member_client.member_headers,
    )
    assert second.status_code == 409
    assert "detail" in second.json()


def test_email_subject_over_255_400(marketing_member_client: TestClient) -> None:
    """Email subject longer than 255 returns 400."""
    response = marketing_member_client.post(
        ACTIVITY_TYPES_URL,
        json={
            "activity_name": "Long Subject",
            "color": "#FF5733",
            "email_subject_or_audience_notes": "a" * 256,
        },
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert detail["code"] == "EMAIL_SUBJECT_TOO_LONG"


def test_unauthenticated_401(marketing_member_client: TestClient) -> None:
    """Missing token returns 401."""
    response = marketing_member_client.post(
        ACTIVITY_TYPES_URL,
        json={"activity_name": "No Auth", "color": "#FF5733"},
    )
    assert response.status_code == 401
    assert "detail" in response.json()


def test_forbidden_role_403(marketing_member_client: TestClient) -> None:
    """Non marketing-team-member receives 403."""
    response = marketing_member_client.post(
        ACTIVITY_TYPES_URL,
        json={"activity_name": "Forbidden", "color": "#FF5733"},
        headers=marketing_member_client.outsider_headers,
    )
    assert response.status_code == 403
    assert "detail" in response.json()