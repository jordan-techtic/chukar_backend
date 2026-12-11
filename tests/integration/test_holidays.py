"""Integration tests for holiday APIs."""

import uuid

from fastapi.testclient import TestClient

from app.core.security import create_access_token

HOLIDAYS_URL = "/api/v1/marketing-team-member/holidays"


def test_post_holiday_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """POST creates holiday with 201."""
    response = marketing_member_client.post(
        HOLIDAYS_URL,
        headers=member_headers,
        json={
            "holiday_name": "Thanksgiving Day",
            "start_date": "2026-11-25",
            "end_date": "2026-11-25",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert body["data"]["holiday_name"] == "Thanksgiving Day"
    assert body["data"]["id"]


def test_post_holiday_422_invalid_name(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Empty or too-long name returns 422."""
    response = marketing_member_client.post(
        HOLIDAYS_URL,
        headers=member_headers,
        json={
            "holiday_name": "",
            "start_date": "2026-11-25",
            "end_date": "2026-11-25",
        },
    )
    assert response.status_code == 422

    long_name = "x" * 101
    response_long = marketing_member_client.post(
        HOLIDAYS_URL,
        headers=member_headers,
        json={
            "holiday_name": long_name,
            "start_date": "2026-11-25",
            "end_date": "2026-11-25",
        },
    )
    assert response_long.status_code == 422


def test_post_holiday_409_duplicate(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Duplicate holiday name returns 409."""
    payload = {
        "holiday_name": "Christmas Day",
        "start_date": "2026-12-25",
        "end_date": "2026-12-25",
    }
    first = marketing_member_client.post(HOLIDAYS_URL, headers=member_headers, json=payload)
    assert first.status_code == 201

    second = marketing_member_client.post(HOLIDAYS_URL, headers=member_headers, json=payload)
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "HOLIDAY_NAME_EXISTS"


def test_get_holidays_200_pagination(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """GET list returns paginated holidays."""
    marketing_member_client.post(
        HOLIDAYS_URL,
        headers=member_headers,
        json={
            "holiday_name": "Memorial Day",
            "start_date": "2026-05-25",
            "end_date": "2026-05-25",
        },
    )
    response = marketing_member_client.get(
        f"{HOLIDAYS_URL}?page=1&limit=20",
        headers=member_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total_count"] >= 1
    assert data["page"] == 1
    assert data["limit"] == 20
    assert "holidays" in data


def test_get_holiday_by_id_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Unknown holiday id returns 404."""
    response = marketing_member_client.get(
        f"{HOLIDAYS_URL}/{uuid.uuid4()}",
        headers=member_headers,
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "HOLIDAY_NOT_FOUND"


def test_holidays_401(marketing_member_client: TestClient) -> None:
    """Missing auth returns 401."""
    response = marketing_member_client.get(HOLIDAYS_URL)
    assert response.status_code == 401


def test_holidays_403_wrong_role(
    marketing_member_client: TestClient,
    other_user,
) -> None:
    """Non marketing role returns 403."""
    headers = {"Authorization": f"Bearer {create_access_token(str(other_user.id))}"}
    response = marketing_member_client.get(HOLIDAYS_URL, headers=headers)
    assert response.status_code == 403


def test_put_holiday_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """PUT updates holiday fields."""
    created = marketing_member_client.post(
        HOLIDAYS_URL,
        headers=member_headers,
        json={
            "holiday_name": "Labor Day",
            "start_date": "2026-09-07",
            "end_date": "2026-09-07",
        },
    )
    holiday_id = created.json()["data"]["id"]
    response = marketing_member_client.put(
        f"{HOLIDAYS_URL}/{holiday_id}",
        headers=member_headers,
        json={
            "holiday_name": "Labor Day Observance",
            "start_date": "2026-09-06",
            "end_date": "2026-09-07",
        },
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["holiday_name"] == "Labor Day Observance"
    assert data["status"] == "active"
    assert data["start_date"] == "2026-09-06"


def test_put_holiday_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """PUT unknown id returns 404."""
    response = marketing_member_client.put(
        f"{HOLIDAYS_URL}/{uuid.uuid4()}",
        headers=member_headers,
        json={"holiday_name": "Missing"},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "HOLIDAY_NOT_FOUND"


def test_put_holiday_409_duplicate_name(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """PUT rename to existing holiday name returns 409."""
    marketing_member_client.post(
        HOLIDAYS_URL,
        headers=member_headers,
        json={
            "holiday_name": "New Year's Day",
            "start_date": "2026-01-01",
            "end_date": "2026-01-01",
        },
    )
    second = marketing_member_client.post(
        HOLIDAYS_URL,
        headers=member_headers,
        json={
            "holiday_name": "Independence Day",
            "start_date": "2026-07-04",
            "end_date": "2026-07-04",
        },
    )
    holiday_id = second.json()["data"]["id"]
    response = marketing_member_client.put(
        f"{HOLIDAYS_URL}/{holiday_id}",
        headers=member_headers,
        json={"holiday_name": "New Year's Day"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "HOLIDAY_NAME_EXISTS"


def test_put_holiday_401(marketing_member_client: TestClient) -> None:
    """Unauthenticated PUT returns 401."""
    response = marketing_member_client.put(
        f"{HOLIDAYS_URL}/{uuid.uuid4()}",
        json={"holiday_name": "Test"},
    )
    assert response.status_code == 401


def test_post_holiday_422_missing_fields(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Missing required create fields returns 422."""
    response = marketing_member_client.post(
        HOLIDAYS_URL,
        headers=member_headers,
        json={"holiday_name": "Incomplete"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"