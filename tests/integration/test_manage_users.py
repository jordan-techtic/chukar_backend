"""Integration tests for manage-users APIs."""

from fastapi.testclient import TestClient

from app.core.security import create_access_token

USERS_URL = "/api/v1/marketing-team-member/users"


def test_get_users_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    regular_user,
) -> None:
    """GET returns paginated users with required fields."""
    response = marketing_member_client.get(USERS_URL, headers=member_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["page"] == 1
    assert data["limit"] == 20
    assert data["total_count"] >= 1
    assert "items" in data
    row = next(item for item in data["users"] if item["email"] == regular_user.email)
    assert row["role"] in {"Admin", "User"}
    assert row["roles"]
    assert row["status"] in {"active", "inactive"}
    assert row["last_active"]


def test_get_users_search(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """GET search filters by email."""
    response = marketing_member_client.get(
        USERS_URL,
        headers=member_headers,
        params={"search": "admin@test"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["total_count"] >= 1


def test_get_users_422_invalid_limit(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Invalid limit returns 422."""
    response = marketing_member_client.get(
        f"{USERS_URL}?limit=101",
        headers=member_headers,
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_get_users_401(marketing_member_client: TestClient) -> None:
    """Unauthenticated GET returns 401."""
    assert marketing_member_client.get(USERS_URL).status_code == 401


def test_post_invite_user_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """POST invite creates user with 201."""
    response = marketing_member_client.post(
        USERS_URL,
        headers=member_headers,
        json={"email": "john.doe@company.com", "role": "Admin"},
    )
    assert response.status_code == 201
    data = response.json()["data"]
    assert data["email"] == "john.doe@company.com"
    assert data["role"] == "Admin"
    assert data["roles"] == ["Admin"]


def test_post_invite_user_409_duplicate(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    regular_user,
) -> None:
    """Duplicate email returns 409."""
    response = marketing_member_client.post(
        USERS_URL,
        headers=member_headers,
        json={"email": regular_user.email, "role": "User"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EMAIL_ALREADY_EXISTS"


def test_post_invite_user_422_invalid_email(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Invalid email returns 422."""
    response = marketing_member_client.post(
        USERS_URL,
        headers=member_headers,
        json={"email": "not-an-email", "role": "User"},
    )
    assert response.status_code == 422


def test_post_invite_user_401(marketing_member_client: TestClient) -> None:
    """Unauthenticated POST returns 401."""
    response = marketing_member_client.post(
        USERS_URL,
        json={"email": "x@y.com", "role": "User"},
    )
    assert response.status_code == 401


def test_get_users_200_viewer(
    marketing_member_client: TestClient,
    other_user,
) -> None:
    """Authenticated non-marketing user can list users."""
    headers = {"Authorization": f"Bearer {create_access_token(str(other_user.id))}"}
    response = marketing_member_client.get(USERS_URL, headers=headers)
    assert response.status_code == 200