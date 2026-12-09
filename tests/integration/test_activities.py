"""Integration tests for marketing activity APIs."""

from fastapi.testclient import TestClient

from app.main import create_app

_VALID_PAYLOAD = {
    "activity_name": "Summer Campaign",
    "event_title": "Summer Campaign",
    "event_subtitle": "Offers wave 1",
    "activity_type": "Blog",
    "description": "Drive awareness across blog and email.",
    "end_date": "2026-08-15",
    "full_name": "Jane Doe",
}


def test_create_activity_returns_201(marketing_member_client: TestClient) -> None:
    """POST creates activity with 201."""
    response = marketing_member_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=marketing_member_client.member_headers,
        json=_VALID_PAYLOAD,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    data = body["data"]
    assert data["activity_name"] == "Summer Campaign"
    assert data["activity_type"] == "Blog"
    assert data["end_date"] == "2026-08-15"


def test_create_activity_validation_empty_title(marketing_member_client: TestClient) -> None:
    """Empty event_title returns 422."""
    payload = {**_VALID_PAYLOAD, "event_title": ""}
    response = marketing_member_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=marketing_member_client.member_headers,
        json=payload,
    )
    assert response.status_code == 422
    assert "detail" in response.json()


def test_create_activity_validation_activity_name_length(marketing_member_client: TestClient) -> None:
    """activity_name over 100 chars returns 422."""
    payload = {**_VALID_PAYLOAD, "activity_name": "x" * 101}
    response = marketing_member_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=marketing_member_client.member_headers,
        json=payload,
    )
    assert response.status_code == 422


def test_create_activity_invalid_type_returns_400(marketing_member_client: TestClient) -> None:
    """Invalid activity_type returns 400."""
    payload = {**_VALID_PAYLOAD, "activity_type": "Not A Real Type"}
    response = marketing_member_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=marketing_member_client.member_headers,
        json=payload,
    )
    assert response.status_code == 400
    assert "detail" in response.json()


def test_create_activity_invalid_end_date_returns_400(marketing_member_client: TestClient) -> None:
    """Invalid end_date format returns 400."""
    payload = {**_VALID_PAYLOAD, "end_date": "not-a-date"}
    response = marketing_member_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=marketing_member_client.member_headers,
        json=payload,
    )
    assert response.status_code == 400


def test_create_activity_duplicate_event_title(marketing_member_client: TestClient) -> None:
    """Duplicate event_title returns 409."""
    first = marketing_member_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=marketing_member_client.member_headers,
        json=_VALID_PAYLOAD,
    )
    assert first.status_code == 201
    duplicate = marketing_member_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=marketing_member_client.member_headers,
        json={
            **_VALID_PAYLOAD,
            "activity_name": "Different Name",
            "end_date": "2026-09-01",
        },
    )
    assert duplicate.status_code == 409


def test_create_activity_duplicate_name_same_end_date(marketing_member_client: TestClient) -> None:
    """Duplicate activity_name on same end_date returns 409."""
    first = marketing_member_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=marketing_member_client.member_headers,
        json=_VALID_PAYLOAD,
    )
    assert first.status_code == 201
    duplicate = marketing_member_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=marketing_member_client.member_headers,
        json={
            **_VALID_PAYLOAD,
            "event_title": "Other Title",
            "event_subtitle": "Other subtitle",
        },
    )
    assert duplicate.status_code == 409


def test_create_activity_unauthenticated_returns_401() -> None:
    """Missing token returns 401."""
    with TestClient(create_app()) as client:
        response = client.post(
            "/api/v1/marketing-team-member/activities",
            json=_VALID_PAYLOAD,
        )
    assert response.status_code == 401


def test_create_activity_forbidden_wrong_role(marketing_member_client: TestClient) -> None:
    """Wrong role returns 403."""
    response = marketing_member_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=marketing_member_client.outsider_headers,
        json=_VALID_PAYLOAD,
    )
    assert response.status_code == 403


def test_create_activity_fe_activity_type(marketing_member_client: TestClient) -> None:
    """Frontend activity type values are accepted."""
    payload = {
        **_VALID_PAYLOAD,
        "activity_name": "Seasonal push",
        "event_title": "Seasonal push",
        "activity_type": "Offers and Campaigns",
        "end_date": "2026-11-01",
    }
    response = marketing_member_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=marketing_member_client.member_headers,
        json=payload,
    )
    assert response.status_code == 201