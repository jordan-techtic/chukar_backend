"""Integration tests for marketing team member profile APIs."""

from fastapi.testclient import TestClient

PROFILE_URL = "/api/v1/marketing-team-member/profile"
PASSWORD_URL = "/api/v1/marketing-team-member/profile/password"


def test_put_profile_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Successful profile update returns 200 and profile data."""
    response = marketing_member_client.put(
        PROFILE_URL,
        headers=member_headers,
        json={
            "first_name": "Amy",
            "last_name": "Morse",
            "email": "amy.morse@calendarflow.io",
            "phone_number": "+01 54545 45454",
            "bio": "Tell us about yourself...",
            "current_password": "Str0ng!Pass",
            "unrecognized_field": "ignored",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["message"]
    assert body["data"]["first_name"] == "Amy"
    assert body["data"]["email"] == "amy.morse@calendarflow.io"
    assert body["data"]["role"] == "marketing-team-member"


def test_put_profile_422_missing_fields(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Missing required fields return 422."""
    response = marketing_member_client.put(
        PROFILE_URL,
        headers=member_headers,
        json={"first_name": "Amy"},
    )
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["detail"]


def test_put_profile_409_duplicate_email(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    other_user,
) -> None:
    """Duplicate email returns 409."""
    response = marketing_member_client.put(
        PROFILE_URL,
        headers=member_headers,
        json={
            "first_name": "Jane",
            "last_name": "Member",
            "email": other_user.email,
            "current_password": "Str0ng!Pass",
        },
    )
    assert response.status_code == 409
    body = response.json()
    assert body["error"]["code"] == "EMAIL_ALREADY_EXISTS"
    assert body["detail"]


def test_patch_password_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Password change succeeds with valid credentials."""
    response = marketing_member_client.patch(
        PASSWORD_URL,
        headers=member_headers,
        json={
            "current_password": "Str0ng!Pass",
            "new_password": "NewStr0ng!Pass",
            "confirm_password": "NewStr0ng!Pass",
        },
    )
    assert response.status_code == 200
    assert response.json()["message"]


def test_patch_password_400_mismatch(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Password confirm mismatch returns 400."""
    response = marketing_member_client.patch(
        PASSWORD_URL,
        headers=member_headers,
        json={
            "current_password": "Str0ng!Pass",
            "new_password": "NewStr0ng!Pass",
            "confirm_password": "Mismatch!12",
        },
    )
    assert response.status_code == 400
    body = response.json()
    assert body["error"]["code"] == "PASSWORD_MISMATCH"


def test_patch_password_400_wrong_current(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Wrong current password returns 400 (401 is reserved for bad/missing tokens)."""
    response = marketing_member_client.patch(
        PASSWORD_URL,
        headers=member_headers,
        json={
            "current_password": "WrongPass!1",
            "new_password": "NewStr0ng!Pass",
            "confirm_password": "NewStr0ng!Pass",
        },
    )
    assert response.status_code == 400
    body = response.json()
    assert body["error"]["code"] == "INVALID_CURRENT_PASSWORD"


def test_profile_401_without_token(marketing_member_client: TestClient) -> None:
    """Unauthenticated requests return 401."""
    response = marketing_member_client.put(
        PROFILE_URL,
        json={
            "first_name": "Amy",
            "last_name": "Morse",
            "email": "amy@calendarflow.io",
        },
    )
    assert response.status_code == 401
    assert response.json()["detail"]


def test_put_profile_email_change_requires_current_password(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Changing email without current_password is rejected with 400."""
    response = marketing_member_client.put(
        PROFILE_URL,
        headers=member_headers,
        json={"first_name": "Amy", "last_name": "Morse", "email": "amy.new@calendarflow.io"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "CURRENT_PASSWORD_REQUIRED"


def test_put_profile_email_change_wrong_current_password_400(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Wrong current_password on email change returns 400, not 401."""
    response = marketing_member_client.put(
        PROFILE_URL,
        headers=member_headers,
        json={
            "first_name": "Amy",
            "last_name": "Morse",
            "email": "amy.new@calendarflow.io",
            "current_password": "WrongPass!1",
        },
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_CURRENT_PASSWORD"


def test_put_profile_email_lowercased_and_case_change_needs_no_password(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    regular_user,
) -> None:
    """Email is stored lowercase; re-submitting own email in other case is not a change."""
    response = marketing_member_client.put(
        PROFILE_URL,
        headers=member_headers,
        json={"first_name": "Amy", "last_name": "Morse", "email": regular_user.email.upper()},
    )
    assert response.status_code == 200
    assert response.json()["data"]["email"] == regular_user.email.lower()


def test_put_profile_409_duplicate_email_case_insensitive(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    other_user,
) -> None:
    """Duplicate check ignores case."""
    response = marketing_member_client.put(
        PROFILE_URL,
        headers=member_headers,
        json={
            "first_name": "Jane",
            "last_name": "Member",
            "email": other_user.email.upper(),
            "current_password": "Str0ng!Pass",
        },
    )
    assert response.status_code == 409


def test_patch_password_over_72_bytes_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """bcrypt cannot hash >72 bytes: reject with 422 instead of a 500."""
    long_pw = "Aa1!" + "x" * 80
    response = marketing_member_client.patch(
        PASSWORD_URL,
        headers=member_headers,
        json={
            "current_password": "Str0ng!Pass",
            "new_password": long_pw,
            "confirm_password": long_pw,
        },
    )
    assert response.status_code == 422
