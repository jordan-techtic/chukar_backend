"""Integration tests for holiday APIs."""

import uuid

from fastapi.testclient import TestClient

from app.main import create_app


def test_create_holiday_returns_201(marketing_member_client: TestClient) -> None:
    """POST creates holiday with 201."""
    response = marketing_member_client.post(
        "/api/v1/marketing-team-member/holidays",
        headers=marketing_member_client.member_headers,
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


def test_create_holiday_validation_error(marketing_member_client: TestClient) -> None:
    """Invalid holiday_name returns 422 detail."""
    response = marketing_member_client.post(
        "/api/v1/marketing-team-member/holidays",
        headers=marketing_member_client.member_headers,
        json={
            "holiday_name": "",
            "start_date": "2026-11-25",
            "end_date": "2026-11-25",
        },
    )
    assert response.status_code == 422
    assert "detail" in response.json()


def test_create_holiday_duplicate_name_conflict(marketing_member_client: TestClient) -> None:
    """Duplicate holiday name returns 409."""
    payload = {
        "holiday_name": "New Year's Day",
        "start_date": "2026-01-01",
        "end_date": "2026-01-01",
    }
    first = marketing_member_client.post(
        "/api/v1/marketing-team-member/holidays",
        headers=marketing_member_client.member_headers,
        json=payload,
    )
    assert first.status_code == 201
    second = marketing_member_client.post(
        "/api/v1/marketing-team-member/holidays",
        headers=marketing_member_client.member_headers,
        json=payload,
    )
    assert second.status_code == 409
    assert "detail" in second.json()


def test_list_holidays_pagination(marketing_member_client: TestClient) -> None:
    """GET returns paginated holidays."""
    for index in range(3):
        marketing_member_client.post(
            "/api/v1/marketing-team-member/holidays",
            headers=marketing_member_client.member_headers,
            json={
                "holiday_name": f"Holiday {index}",
                "start_date": "2026-01-01",
                "end_date": "2026-01-01",
            },
        )
    response = marketing_member_client.get(
        "/api/v1/marketing-team-member/holidays?page=1&limit=2",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert len(data["holidays"]) == 2
    assert data["total_count"] >= 3
    assert data["has_next"] is True


def test_list_holidays_search_filter(marketing_member_client: TestClient) -> None:
    """Search query filters holiday names."""
    marketing_member_client.post(
        "/api/v1/marketing-team-member/holidays",
        headers=marketing_member_client.member_headers,
        json={
            "holiday_name": "Christmas Day",
            "start_date": "2026-12-25",
            "end_date": "2026-12-25",
        },
    )
    response = marketing_member_client.get(
        "/api/v1/marketing-team-member/holidays?search=Christmas",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 200
    names = [item["holiday_name"] for item in response.json()["data"]["holidays"]]
    assert names == ["Christmas Day"]


def test_get_holiday_not_found(marketing_member_client: TestClient) -> None:
    """Unknown id returns 404."""
    response = marketing_member_client.get(
        f"/api/v1/marketing-team-member/holidays/{uuid.uuid4()}",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 404


def test_unauthenticated_returns_401() -> None:
    """Missing token returns 401."""
    with TestClient(create_app()) as client:
        response = client.get("/api/v1/marketing-team-member/holidays")
    assert response.status_code == 401


def test_forbidden_for_wrong_role(marketing_member_client: TestClient) -> None:
    """Non marketing-team-member receives 403."""
    response = marketing_member_client.get(
        "/api/v1/marketing-team-member/holidays",
        headers=marketing_member_client.outsider_headers,
    )
    assert response.status_code == 403


def test_invalid_pagination_returns_422(marketing_member_client: TestClient) -> None:
    """Invalid limit returns 422."""
    response = marketing_member_client.get(
        "/api/v1/marketing-team-member/holidays?limit=0",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 422