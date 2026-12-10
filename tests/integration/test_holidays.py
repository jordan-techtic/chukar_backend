"""Integration tests for marketing company holidays (CF-305)."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

HOLIDAYS_URL = "/api/v1/marketing-team-member/holidays"

HOLIDAY_PAYLOAD = {
    "holiday_name": "4th of July",
    "start_date": "2026-07-04",
    "end_date": "2026-07-04",
}


def test_list_holidays_200(marketing_member_client: TestClient) -> None:
    marketing_member_client.post(
        HOLIDAYS_URL,
        json=HOLIDAY_PAYLOAD,
        headers=marketing_member_client.member_headers,
    )
    response = marketing_member_client.get(
        f"{HOLIDAYS_URL}?page=1&limit=10&search=July",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    data = body["data"]
    assert data["total_count"] >= 1
    assert data["holidays"][0]["holiday_name"] == HOLIDAY_PAYLOAD["holiday_name"]
    assert data["holidays"][0]["status"] == "active"
    assert data["holidays"][0]["name"] == HOLIDAY_PAYLOAD["holiday_name"]
    assert data["has_previous"] is False


def test_create_holiday_201(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.post(
        HOLIDAYS_URL,
        json=HOLIDAY_PAYLOAD,
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 201
    data = response.json()["data"]
    assert data["holiday_name"] == HOLIDAY_PAYLOAD["holiday_name"]
    assert data["company"]
    assert data["id"]


def test_create_missing_fields_422(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.post(
        HOLIDAYS_URL,
        json={"holiday_name": "Incomplete"},
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 422
    assert "detail" in response.json()


def test_duplicate_holiday_name_409(marketing_member_client: TestClient) -> None:
    marketing_member_client.post(
        HOLIDAYS_URL,
        json=HOLIDAY_PAYLOAD,
        headers=marketing_member_client.member_headers,
    )
    dup = marketing_member_client.post(
        HOLIDAYS_URL,
        json=HOLIDAY_PAYLOAD,
        headers=marketing_member_client.member_headers,
    )
    assert dup.status_code == 409


def test_update_holiday_200(marketing_member_client: TestClient) -> None:
    created = marketing_member_client.post(
        HOLIDAYS_URL,
        json={**HOLIDAY_PAYLOAD, "holiday_name": "Labor Day"},
        headers=marketing_member_client.member_headers,
    ).json()["data"]
    response = marketing_member_client.put(
        f"{HOLIDAYS_URL}/{created['id']}",
        json={"holiday_name": "Labor Day Observed"},
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 200
    assert response.json()["data"]["holiday_name"] == "Labor Day Observed"


def test_update_missing_holiday_404(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.put(
        f"{HOLIDAYS_URL}/{uuid.uuid4()}",
        json={"holiday_name": "Missing"},
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 404


def test_unauthenticated_401(marketing_member_client: TestClient) -> None:
    assert marketing_member_client.get(HOLIDAYS_URL).status_code == 401


def test_viewer_can_manage_holidays(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.post(
        HOLIDAYS_URL,
        json={
            "holiday_name": "Memorial Day",
            "start_date": "2026-05-25",
            "end_date": "2026-05-25",
        },
        headers=marketing_member_client.outsider_headers,
    )
    assert response.status_code == 201