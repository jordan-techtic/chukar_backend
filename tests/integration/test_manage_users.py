"""Integration tests for manage-users APIs (CF-325 invite-user)."""

from fastapi.testclient import TestClient

from app.core.security import create_access_token

USERS_URL = "/api/v1/marketing-team-member/users"
INVITE_URL = "/api/v1/marketing-team-member/invite"


def _invite_payload(**overrides: object) -> dict[str, object]:
    """Build a valid invite request body."""
    body: dict[str, object] = {
        "first_name": "John",
        "last_name": "Doe",
        "email": "john.doe@example.com",
        "phone_number": "1234567890",
        "role": "Admin",
        "bio": "A brief bio about John.",
        "terms_accepted": True,
    }
    body.update(overrides)
    return body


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
    assert row["status"] in {"active", "invited", "inactive"}
    # last_active is the last login; null until the user has logged in.
    assert "last_active" in row


def test_get_users_search(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """GET search filters by email."""
    response = marketing_member_client.get(
        USERS_URL,
        headers=member_headers,
        params={"search": "user@test"},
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
    assert "detail" in response.json()


def test_get_users_401(marketing_member_client: TestClient) -> None:
    """Unauthenticated GET returns 401."""
    response = marketing_member_client.get(USERS_URL)
    assert response.status_code == 401
    assert "detail" in response.json()


def test_get_users_403_wrong_role(
    marketing_member_client: TestClient,
    other_user,
) -> None:
    """Non-marketing role receives 403 on user list."""
    headers = {"Authorization": f"Bearer {create_access_token(str(other_user.id))}"}
    response = marketing_member_client.get(USERS_URL, headers=headers)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"
    assert "detail" in response.json()


def test_post_invite_201_full_payload(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """POST /invite creates user with 201 and full profile fields."""
    response = marketing_member_client.post(
        INVITE_URL,
        headers=member_headers,
        json=_invite_payload(email="john.doe@company.com"),
    )
    assert response.status_code == 201
    body = response.json()
    data = body["data"]
    assert body["success"] is True
    assert data["email"] == "john.doe@company.com"
    assert data["first_name"] == "John"
    assert data["last_name"] == "Doe"
    assert data["phone_number"] == "1234567890"
    assert data["bio"] == "A brief bio about John."
    assert data["role"] == "Admin"
    assert data["roles"] == ["Admin"]
    assert data["created_at"]
    assert data["updated_at"]


def test_post_invite_409_duplicate(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    regular_user,
) -> None:
    """Duplicate email returns 409."""
    response = marketing_member_client.post(
        INVITE_URL,
        headers=member_headers,
        json=_invite_payload(email=regular_user.email, role="User"),
    )
    assert response.status_code == 409
    body = response.json()
    assert body["error"]["code"] == "EMAIL_ALREADY_EXISTS"
    assert "detail" in body


def test_post_invite_422_missing_first_name(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Missing first_name returns 422."""
    payload = _invite_payload()
    del payload["first_name"]
    response = marketing_member_client.post(INVITE_URL, headers=member_headers, json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_post_invite_422_invalid_email(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Invalid email returns 422."""
    response = marketing_member_client.post(
        INVITE_URL,
        headers=member_headers,
        json=_invite_payload(email="not-an-email"),
    )
    assert response.status_code == 422
    assert "detail" in response.json()


def test_post_invite_422_terms_not_accepted(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """terms_accepted false returns 422."""
    response = marketing_member_client.post(
        INVITE_URL,
        headers=member_headers,
        json=_invite_payload(terms_accepted=False),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_post_invite_401(marketing_member_client: TestClient) -> None:
    """Unauthenticated POST returns 401."""
    response = marketing_member_client.post(INVITE_URL, json=_invite_payload())
    assert response.status_code == 401


def test_post_invite_403_wrong_role(
    marketing_member_client: TestClient,
    other_user,
) -> None:
    """Non-marketing role receives 403 on invite."""
    headers = {"Authorization": f"Bearer {create_access_token(str(other_user.id))}"}
    response = marketing_member_client.post(
        INVITE_URL,
        headers=headers,
        json=_invite_payload(email="other.invite@test.com"),
    )
    assert response.status_code == 403

# --- CF-322 POST /users (restored from PR #4; regressed by PR #5) -----------------------


def test_post_users_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """POST /users with {email, role} creates an invited user with 201."""
    response = marketing_member_client.post(
        USERS_URL,
        headers=member_headers,
        json={"email": "john.doe@company.com", "role": "Admin"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert body["message"] == "User invited successfully."
    data = body["data"]
    assert data["id"]
    assert data["email"] == "john.doe@company.com"
    assert data["role"] == "Admin"
    assert data["roles"] == ["Admin"]
    assert data["status"] == "invited"
    assert "email_sent" in data


def test_post_users_409_duplicate(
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
    assert "detail" in response.json()


def test_post_users_409_duplicate_different_case(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    regular_user,
) -> None:
    """Email uniqueness is case-insensitive."""
    response = marketing_member_client.post(
        USERS_URL,
        headers=member_headers,
        json={"email": regular_user.email.upper(), "role": "User"},
    )
    assert response.status_code == 409


def test_post_users_422_invalid_email(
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


def test_post_users_422_invalid_role(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Role outside Admin/User returns 422."""
    response = marketing_member_client.post(
        USERS_URL,
        headers=member_headers,
        json={"email": "x@y.com", "role": "Owner"},
    )
    assert response.status_code == 422


def test_post_users_401(marketing_member_client: TestClient) -> None:
    """Unauthenticated POST /users returns 401."""
    response = marketing_member_client.post(
        USERS_URL,
        json={"email": "x@y.com", "role": "User"},
    )
    assert response.status_code == 401


def test_post_users_403_wrong_role(
    marketing_member_client: TestClient,
    other_user,
) -> None:
    """Non-admin (non marketing-team-member) role receives 403 on POST /users."""
    headers = {"Authorization": f"Bearer {create_access_token(str(other_user.id))}"}
    response = marketing_member_client.post(
        USERS_URL,
        headers=headers,
        json={"email": "x@y.com", "role": "User"},
    )
    assert response.status_code == 403


def test_invite_409_when_post_users_created_same_email(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Both create routes share one service: duplicates detected across routes."""
    first = marketing_member_client.post(
        USERS_URL,
        headers=member_headers,
        json={"email": "shared@company.com", "role": "User"},
    )
    assert first.status_code == 201
    second = marketing_member_client.post(
        INVITE_URL,
        headers=member_headers,
        json=_invite_payload(email="Shared@Company.com"),
    )
    assert second.status_code == 409
