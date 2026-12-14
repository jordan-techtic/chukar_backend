"""Regression tests: invite -> accept -> login, tokens and user admin (CF-322/325/316)."""

from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.models.user import User, UserInvite

USERS_URL = "/api/v1/marketing-team-member/users"
INVITE_URL = "/api/v1/marketing-team-member/invite"
LOGIN_URL = "/api/v1/auth/login"
REFRESH_URL = "/api/v1/auth/refresh"
ACCEPT_URL = "/api/v1/auth/accept-invite"
PROFILE_URL = "/api/v1/marketing-team-member/profile"
PASSWORD_URL = "/api/v1/marketing-team-member/profile/password"

MEMBER_PASSWORD = "Str0ng!Pass"
NEW_PASSWORD = "Inv1ted!Pass"


@pytest.fixture
def invite_mailer(mocker):
    """Capture invite emails (pretend SendGrid accepted them)."""
    return mocker.patch(
        "app.clients.sendgrid_client.SendGridClient.send_user_invite_email",
        return_value=True,
    )


def _token_from(mailer) -> str:
    """Extract the raw invite token from the invite_url passed to SendGrid."""
    url = mailer.call_args.kwargs["invite_url"]
    return parse_qs(urlparse(url).query)["token"][0]


def _login(client: TestClient, email: str, password: str):
    return client.post(LOGIN_URL, json={"email": email, "password": password})


def _accept(client: TestClient, token: str, password: str = NEW_PASSWORD):
    return client.post(
        ACCEPT_URL,
        json={"token": token, "password": password, "confirm_password": password},
    )


# --- Login ---------------------------------------------------------------------------


def test_login_returns_access_and_refresh_tokens(
    marketing_member_client: TestClient, regular_user: User
) -> None:
    response = _login(marketing_member_client, regular_user.email, MEMBER_PASSWORD)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["token_type"] == "bearer"
    assert data["access_token"] and data["refresh_token"]
    me = marketing_member_client.get(
        USERS_URL, headers={"Authorization": f"Bearer {data['access_token']}"}
    )
    assert me.status_code == 200


def test_login_email_is_case_insensitive(
    marketing_member_client: TestClient, regular_user: User
) -> None:
    response = _login(marketing_member_client, "  USER@Test.COM ", MEMBER_PASSWORD)
    assert response.status_code == 200


def test_login_wrong_password_and_unknown_email_same_error(
    marketing_member_client: TestClient, regular_user: User
) -> None:
    wrong_pw = _login(marketing_member_client, regular_user.email, "Wrong!Pass1")
    unknown = _login(marketing_member_client, "nobody@test.com", "Wrong!Pass1")
    assert wrong_pw.status_code == unknown.status_code == 401
    assert wrong_pw.json()["error"] == unknown.json()["error"]
    assert wrong_pw.json()["message"] == unknown.json()["message"]


def test_login_inactive_user_rejected(
    marketing_member_client: TestClient, inactive_user: User
) -> None:
    response = _login(marketing_member_client, inactive_user.email, MEMBER_PASSWORD)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_login_password_over_72_bytes_is_422_not_500(
    marketing_member_client: TestClient, regular_user: User
) -> None:
    response = _login(marketing_member_client, regular_user.email, "Aa1!" + "é" * 40)
    assert response.status_code == 422


def test_login_sets_last_active_and_profile_edit_does_not(
    marketing_member_client: TestClient,
    marketing_session: Session,
    regular_user: User,
    admin_headers: dict[str, str],
) -> None:
    before = marketing_member_client.get(USERS_URL, headers=admin_headers).json()["data"]["users"]
    row = next(u for u in before if u["email"] == regular_user.email)
    assert row["last_active"] is None

    tokens = _login(marketing_member_client, regular_user.email, MEMBER_PASSWORD).json()["data"]
    after_login = marketing_member_client.get(USERS_URL, headers=admin_headers).json()["data"]
    row = next(u for u in after_login["users"] if u["email"] == regular_user.email)
    assert row["last_active"]
    stamp = row["last_active"]

    edit = marketing_member_client.put(
        PROFILE_URL,
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
        json={"first_name": "Renamed", "last_name": "User", "email": regular_user.email},
    )
    assert edit.status_code == 200
    after_edit = marketing_member_client.get(USERS_URL, headers=admin_headers).json()["data"]
    row = next(u for u in after_edit["users"] if u["email"] == regular_user.email)
    assert row["last_active"] == stamp


# --- Token semantics -------------------------------------------------------------------


def test_refresh_issues_new_pair(marketing_member_client: TestClient, regular_user: User) -> None:
    tokens = _login(marketing_member_client, regular_user.email, MEMBER_PASSWORD).json()["data"]
    response = marketing_member_client.post(
        REFRESH_URL, json={"refresh_token": tokens["refresh_token"]}
    )
    assert response.status_code == 200
    new_access = response.json()["data"]["access_token"]
    ok = marketing_member_client.get(USERS_URL, headers={"Authorization": f"Bearer {new_access}"})
    assert ok.status_code == 200


def test_refresh_token_cannot_be_used_as_access_token(
    marketing_member_client: TestClient, regular_user: User
) -> None:
    tokens = _login(marketing_member_client, regular_user.email, MEMBER_PASSWORD).json()["data"]
    response = marketing_member_client.get(
        USERS_URL, headers={"Authorization": f"Bearer {tokens['refresh_token']}"}
    )
    assert response.status_code == 401


def test_access_token_cannot_be_used_to_refresh(
    marketing_member_client: TestClient, regular_user: User
) -> None:
    tokens = _login(marketing_member_client, regular_user.email, MEMBER_PASSWORD).json()["data"]
    response = marketing_member_client.post(
        REFRESH_URL, json={"refresh_token": tokens["access_token"]}
    )
    assert response.status_code == 401


def test_password_change_revokes_old_tokens(
    marketing_member_client: TestClient, regular_user: User
) -> None:
    tokens = _login(marketing_member_client, regular_user.email, MEMBER_PASSWORD).json()["data"]
    old = {"Authorization": f"Bearer {tokens['access_token']}"}
    changed = marketing_member_client.patch(
        PASSWORD_URL,
        headers=old,
        json={
            "current_password": MEMBER_PASSWORD,
            "new_password": "N3w!Password",
            "confirm_password": "N3w!Password",
        },
    )
    assert changed.status_code == 200
    assert marketing_member_client.get(USERS_URL, headers=old).status_code == 401
    assert (
        marketing_member_client.post(
            REFRESH_URL, json={"refresh_token": tokens["refresh_token"]}
        ).status_code
        == 401
    )
    assert _login(marketing_member_client, regular_user.email, "N3w!Password").status_code == 200


# --- Invite flow -----------------------------------------------------------------------


def test_invited_user_is_invited_and_cannot_login_until_accepting(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    marketing_session: Session,
    invite_mailer,
) -> None:
    created = marketing_member_client.post(
        USERS_URL, headers=member_headers, json={"email": "New.Person@Example.com", "role": "User"}
    )
    assert created.status_code == 201
    data = created.json()["data"]
    assert data["email"] == "new.person@example.com"
    assert data["status"] == "invited"
    assert data["email_sent"] is True
    assert "token" not in data

    token = _token_from(invite_mailer)
    assert len(token) >= 43  # 32 bytes urlsafe-b64
    invite = marketing_session.scalars(select(UserInvite)).one()
    assert invite.token_hash != token and token not in invite.token_hash

    listing = marketing_member_client.get(USERS_URL, headers=member_headers).json()["data"]
    row = next(u for u in listing["users"] if u["email"] == "new.person@example.com")
    assert row["status"] == "invited"

    assert (
        _login(marketing_member_client, "new.person@example.com", NEW_PASSWORD).status_code == 401
    )

    accepted = _accept(marketing_member_client, token)
    assert accepted.status_code == 200
    assert accepted.json()["data"]["access_token"]

    assert (
        _login(marketing_member_client, "new.person@example.com", NEW_PASSWORD).status_code == 200
    )
    listing = marketing_member_client.get(USERS_URL, headers=member_headers).json()["data"]
    row = next(u for u in listing["users"] if u["email"] == "new.person@example.com")
    assert row["status"] == "active"


def test_invite_route_uses_same_flow(
    marketing_member_client: TestClient, member_headers: dict[str, str], invite_mailer
) -> None:
    created = marketing_member_client.post(
        INVITE_URL,
        headers=member_headers,
        json={
            "first_name": "John",
            "last_name": "Doe",
            "email": "John.Doe@Example.com",
            "role": "Admin",
            "terms_accepted": True,
        },
    )
    assert created.status_code == 201
    assert created.json()["data"]["email"] == "john.doe@example.com"
    assert created.json()["data"]["email_sent"] is True
    assert invite_mailer.call_args.kwargs["invite_url"].startswith("http")
    assert _accept(marketing_member_client, _token_from(invite_mailer)).status_code == 200


def test_invite_token_is_single_use(
    marketing_member_client: TestClient, member_headers: dict[str, str], invite_mailer
) -> None:
    marketing_member_client.post(
        USERS_URL, headers=member_headers, json={"email": "once@example.com", "role": "User"}
    )
    token = _token_from(invite_mailer)
    assert _accept(marketing_member_client, token).status_code == 200
    again = _accept(marketing_member_client, token, "An0ther!Pass")
    assert again.status_code == 400


def test_expired_invite_token_rejected(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    marketing_session: Session,
    invite_mailer,
) -> None:
    marketing_member_client.post(
        USERS_URL, headers=member_headers, json={"email": "late@example.com", "role": "User"}
    )
    invite = marketing_session.scalars(select(UserInvite)).one()
    invite.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    marketing_session.commit()
    response = _accept(marketing_member_client, _token_from(invite_mailer))
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVITE_TOKEN_EXPIRED"


def test_unknown_invite_token_rejected(marketing_member_client: TestClient) -> None:
    assert _accept(marketing_member_client, "x" * 43).status_code == 400


def test_accept_invite_enforces_password_rules(
    marketing_member_client: TestClient, member_headers: dict[str, str], invite_mailer
) -> None:
    marketing_member_client.post(
        USERS_URL, headers=member_headers, json={"email": "weak@example.com", "role": "User"}
    )
    token = _token_from(invite_mailer)
    weak = _accept(marketing_member_client, token, "weakpassword")
    assert weak.status_code == 400
    mismatch = marketing_member_client.post(
        ACCEPT_URL,
        json={"token": token, "password": NEW_PASSWORD, "confirm_password": "Other!Pass1"},
    )
    assert mismatch.status_code == 400
    # token not consumed by failed attempts
    assert _accept(marketing_member_client, token).status_code == 200


def test_invite_email_failure_is_reported_not_swallowed(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    mocker,
    caplog,
) -> None:
    mocker.patch(
        "app.clients.sendgrid_client.SendGridClient.send_user_invite_email",
        side_effect=RuntimeError("sendgrid down"),
    )
    with caplog.at_level("ERROR"):
        response = marketing_member_client.post(
            USERS_URL, headers=member_headers, json={"email": "fail@example.com", "role": "User"}
        )
    assert response.status_code == 201
    assert response.json()["data"]["email_sent"] is False
    assert any("invite email" in rec.getMessage().lower() for rec in caplog.records)


def test_resend_invite_rotates_token(
    marketing_member_client: TestClient, member_headers: dict[str, str], invite_mailer
) -> None:
    created = marketing_member_client.post(
        USERS_URL, headers=member_headers, json={"email": "resend@example.com", "role": "User"}
    ).json()["data"]
    first = _token_from(invite_mailer)
    resent = marketing_member_client.post(
        f"{USERS_URL}/{created['id']}/invite/resend", headers=member_headers
    )
    assert resent.status_code == 200
    assert resent.json()["data"]["email_sent"] is True
    second = _token_from(invite_mailer)
    assert first != second
    assert _accept(marketing_member_client, first).status_code == 400
    assert _accept(marketing_member_client, second).status_code == 200
    # no longer pending
    again = marketing_member_client.post(
        f"{USERS_URL}/{created['id']}/invite/resend", headers=member_headers
    )
    assert again.status_code == 409


def test_cancel_invite_removes_pending_user(
    marketing_member_client: TestClient, member_headers: dict[str, str], invite_mailer
) -> None:
    created = marketing_member_client.post(
        USERS_URL, headers=member_headers, json={"email": "cancel@example.com", "role": "User"}
    ).json()["data"]
    token = _token_from(invite_mailer)
    cancelled = marketing_member_client.delete(
        f"{USERS_URL}/{created['id']}/invite", headers=member_headers
    )
    assert cancelled.status_code == 200
    assert _accept(marketing_member_client, token).status_code == 400
    # email can be re-invited
    again = marketing_member_client.post(
        USERS_URL, headers=member_headers, json={"email": "cancel@example.com", "role": "User"}
    )
    assert again.status_code == 201


def test_cancel_invite_refused_for_active_user(
    marketing_member_client: TestClient, member_headers: dict[str, str], admin_user: User
) -> None:
    response = marketing_member_client.delete(
        f"{USERS_URL}/{admin_user.id}/invite", headers=member_headers
    )
    assert response.status_code == 409


# --- PATCH /users/{id} -----------------------------------------------------------------


def test_patch_user_role_and_deactivate(
    marketing_member_client: TestClient,
    admin_headers: dict[str, str],
    regular_user: User,
) -> None:
    tokens = _login(marketing_member_client, regular_user.email, MEMBER_PASSWORD).json()["data"]
    promoted = marketing_member_client.patch(
        f"{USERS_URL}/{regular_user.id}", headers=admin_headers, json={"role": "Admin"}
    )
    assert promoted.status_code == 200
    assert promoted.json()["data"]["role"] == "Admin"

    deactivated = marketing_member_client.patch(
        f"{USERS_URL}/{regular_user.id}", headers=admin_headers, json={"is_active": False}
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["data"]["status"] == "inactive"
    old = {"Authorization": f"Bearer {tokens['access_token']}"}
    assert marketing_member_client.get(USERS_URL, headers=old).status_code == 401
    assert _login(marketing_member_client, regular_user.email, MEMBER_PASSWORD).status_code == 401

    reactivated = marketing_member_client.patch(
        f"{USERS_URL}/{regular_user.id}", headers=admin_headers, json={"is_active": True}
    )
    assert reactivated.status_code == 200
    assert reactivated.json()["data"]["status"] == "active"
    # tokens issued before deactivation stay dead
    assert marketing_member_client.get(USERS_URL, headers=old).status_code == 401
    assert _login(marketing_member_client, regular_user.email, MEMBER_PASSWORD).status_code == 200


def test_patch_user_demote_role_removes_admin_access(
    marketing_member_client: TestClient,
    admin_headers: dict[str, str],
    member_headers: dict[str, str],
    regular_user: User,
) -> None:
    response = marketing_member_client.patch(
        f"{USERS_URL}/{regular_user.id}", headers=admin_headers, json={"role": "User"}
    )
    assert response.status_code == 200
    assert marketing_member_client.get(USERS_URL, headers=member_headers).status_code == 403


def test_patch_user_refuses_self_deactivate_or_demote(
    marketing_member_client: TestClient, admin_headers: dict[str, str], admin_user: User
) -> None:
    for body in ({"is_active": False}, {"role": "User"}):
        response = marketing_member_client.patch(
            f"{USERS_URL}/{admin_user.id}", headers=admin_headers, json=body
        )
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "CANNOT_MODIFY_SELF"


def test_patch_user_requires_admin_role(
    marketing_member_client: TestClient, viewer_headers: dict[str, str], regular_user: User
) -> None:
    response = marketing_member_client.patch(
        f"{USERS_URL}/{regular_user.id}", headers=viewer_headers, json={"role": "Admin"}
    )
    assert response.status_code == 403


def test_patch_user_404(marketing_member_client: TestClient, admin_headers: dict[str, str]) -> None:
    response = marketing_member_client.patch(
        f"{USERS_URL}/00000000-0000-0000-0000-000000000000",
        headers=admin_headers,
        json={"role": "Admin"},
    )
    assert response.status_code == 404


def test_patch_cannot_activate_pending_invite(
    marketing_member_client: TestClient, admin_headers: dict[str, str], invite_mailer
) -> None:
    created = marketing_member_client.post(
        USERS_URL, headers=admin_headers, json={"email": "pending@example.com", "role": "User"}
    ).json()["data"]
    response = marketing_member_client.patch(
        f"{USERS_URL}/{created['id']}", headers=admin_headers, json={"is_active": True}
    )
    assert response.status_code == 409


def test_legacy_token_without_version_rejected(
    marketing_member_client: TestClient, regular_user: User
) -> None:
    from jose import jwt

    from app.core.config import get_settings

    settings = get_settings()
    legacy = jwt.encode(
        {
            "sub": str(regular_user.id),
            "type": "access",
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    response = marketing_member_client.get(USERS_URL, headers={"Authorization": f"Bearer {legacy}"})
    assert response.status_code == 401
    # fixture-style tokens (current version) still work
    current = create_access_token(str(regular_user.id))
    ok = marketing_member_client.get(USERS_URL, headers={"Authorization": f"Bearer {current}"})
    assert ok.status_code == 200
