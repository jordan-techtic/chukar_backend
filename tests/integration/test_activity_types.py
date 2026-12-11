"""Integration tests for activity type APIs."""

from fastapi.testclient import TestClient

from app.core.security import create_access_token

ACTIVITY_TYPES_URL = "/api/v1/marketing-team-member/activity-types"

_VALID_BODY = {
    "activity_name": "Email Campaign",
    "description": "Monthly newsletter to subscribers.",
    "email_subject_or_audience_notes": "Audience: Subscribers",
    "color": "#FF5733",
    "category": "Email",
    "unrecognized_hex_input": "ignored",
}


def test_post_activity_type_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """POST creates activity type with 201."""
    response = marketing_member_client.post(
        ACTIVITY_TYPES_URL,
        headers=member_headers,
        json=_VALID_BODY,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert body["data"]["activity_name"] == "Email Campaign"
    assert body["data"]["name"] == "Email Campaign"
    assert body["data"]["color"] == "#FF5733"
    assert body["data"]["id"]


def test_post_activity_type_422_empty_name(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Empty activity name returns 422."""
    response = marketing_member_client.post(
        ACTIVITY_TYPES_URL,
        headers=member_headers,
        json={**_VALID_BODY, "activity_name": ""},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "detail" in response.json()


def test_post_activity_type_422_invalid_color(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Invalid color format returns 422."""
    response = marketing_member_client.post(
        ACTIVITY_TYPES_URL,
        headers=member_headers,
        json={**_VALID_BODY, "color": "not-a-hex"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_post_activity_type_400_email_notes_too_long(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Email notes exceeding 255 characters return 400."""
    response = marketing_member_client.post(
        ACTIVITY_TYPES_URL,
        headers=member_headers,
        json={**_VALID_BODY, "email_subject_or_audience_notes": "n" * 256},
    )
    assert response.status_code == 400
    body = response.json()
    assert body["error"]["code"] == "FIELD_TOO_LONG"
    assert "detail" in body


def test_post_activity_type_409_duplicate(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Duplicate activity name returns 409."""
    first = marketing_member_client.post(
        ACTIVITY_TYPES_URL,
        headers=member_headers,
        json=_VALID_BODY,
    )
    assert first.status_code == 201

    second = marketing_member_client.post(
        ACTIVITY_TYPES_URL,
        headers=member_headers,
        json=_VALID_BODY,
    )
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "ACTIVITY_TYPE_NAME_EXISTS"


def test_post_activity_type_401(marketing_member_client: TestClient) -> None:
    """Unauthenticated request returns 401."""
    response = marketing_member_client.post(ACTIVITY_TYPES_URL, json=_VALID_BODY)
    assert response.status_code == 401
    assert "detail" in response.json()


def test_post_activity_type_403_wrong_role(
    marketing_member_client: TestClient,
    other_user,
) -> None:
    """Non marketing role returns 403."""
    headers = {"Authorization": f"Bearer {create_access_token(str(other_user.id))}"}
    response = marketing_member_client.post(
        ACTIVITY_TYPES_URL,
        headers=headers,
        json=_VALID_BODY,
    )
    assert response.status_code == 403
    assert "detail" in response.json()