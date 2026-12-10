"""Integration tests for manage-users APIs (CF-304)."""

from __future__ import annotations

from fastapi.testclient import TestClient

USERS_URL = "/api/v1/marketing-team-member/users"


def test_list_users_200(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.get(
        f"{USERS_URL}?page=1&limit=10&search=member@",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    data = body["data"]
    assert data["total_count"] >= 1
    user_row = next(u for u in data["users"] if u["email"] == "member@calendarflow.io")
    assert user_row["role"] == "Admin"
    assert user_row["roles"] == ["Admin"]
    assert user_row["status"] == "active"
    assert user_row["last_active"] is not None
    assert user_row["name"]


def test_invite_user_201(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.post(
        USERS_URL,
        json={"email": "john.doe@company.com", "role": "Admin"},
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 201
    data = response.json()["data"]
    assert data["email"] == "john.doe@company.com"
    assert data["role"] == "Admin"
    assert data["id"]


def test_duplicate_email_409(marketing_member_client: TestClient) -> None:
    payload = {"email": "duplicate@company.com", "role": "User"}
    marketing_member_client.post(
        USERS_URL,
        json=payload,
        headers=marketing_member_client.member_headers,
    )
    dup = marketing_member_client.post(
        USERS_URL,
        json=payload,
        headers=marketing_member_client.member_headers,
    )
    assert dup.status_code == 409


def test_invalid_pagination_422(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.get(
        f"{USERS_URL}?page=0&limit=10",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 422


def test_unauthenticated_401(marketing_member_client: TestClient) -> None:
    assert marketing_member_client.get(USERS_URL).status_code == 401


def test_invite_invalid_email_422(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.post(
        USERS_URL,
        json={"email": "not-an-email", "role": "User"},
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 422