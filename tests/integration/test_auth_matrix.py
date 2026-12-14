"""Auth matrix tests: roles, inactive users, missing tokens (CF-316, CF-308, CF-324)."""

from fastapi.testclient import TestClient

PROFILE = "/api/v1/marketing-team-member/profile"
CALENDAR = "/api/v1/marketing-team-member/calendar"
HOLIDAYS = "/api/v1/marketing-team-member/holidays"


def test_profile_invalid_email_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-316: invalid email format returns 422 with detail envelope."""
    resp = marketing_member_client.put(
        PROFILE,
        headers=member_headers,
        json={
            "first_name": "Amy",
            "last_name": "Morse",
            "email": "not-an-email",
        },
    )
    assert resp.status_code == 422
    body = resp.json()
    assert "detail" in body
    assert body["error"]["code"] == "VALIDATION_ERROR"


def test_inactive_user_receives_401(
    api_db_client: TestClient,
    inactive_headers: dict[str, str],
) -> None:
    """CF-316/311: inactive account cannot access authenticated routes."""
    resp = api_db_client.get(CALENDAR, headers=inactive_headers)
    assert resp.status_code == 401
    assert "detail" in resp.json()


def test_calendar_403_wrong_role(
    api_db_client: TestClient,
    viewer_headers: dict[str, str],
) -> None:
    """CF-308: non-marketing role receives 403 on calendar."""
    resp = api_db_client.get(CALENDAR, headers=viewer_headers)
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "FORBIDDEN"


def test_holidays_409_error_envelope(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-324: duplicate holiday returns 409 with standard envelope."""
    payload = {
        "holiday_name": "Unique Holiday",
        "start_date": "2026-06-01",
        "end_date": "2026-06-01",
    }
    assert (
        marketing_member_client.post(HOLIDAYS, headers=member_headers, json=payload).status_code
        == 201
    )
    dup = marketing_member_client.post(HOLIDAYS, headers=member_headers, json=payload)
    assert dup.status_code == 409
    body = dup.json()
    assert "detail" in body
    assert body["error"]["code"] == "HOLIDAY_NAME_EXISTS"
