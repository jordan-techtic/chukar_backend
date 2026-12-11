"""Integration tests for manage-activity screen APIs."""

import uuid

from fastapi.testclient import TestClient

from app.core.security import create_access_token

ACTIVITIES_URL = "/api/v1/marketing-team-member/activities"

_MANAGE_BODY = {
    "activity_name": "Q4 Newsletter",
    "activity_type": "Email send",
    "notes": "Send email to subscribers",
}


def test_post_manage_activity_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Manage-activity create returns 201 with status and created_date."""
    response = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json=_MANAGE_BODY,
    )
    assert response.status_code == 201
    data = response.json()["data"]
    assert data["activity_name"] == "Q4 Newsletter"
    assert data["activity_type"] == "Email send"
    assert data["notes"] == "Send email to subscribers"
    assert data["status"] == "active"
    assert data["created_date"].endswith("Z")


def test_post_manage_activity_422_missing_fields(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Missing activity_type returns 422."""
    response = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json={"activity_name": "Only Name"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_post_manage_activity_409_duplicate_name(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Duplicate activity_name returns 409."""
    first = marketing_member_client.post(ACTIVITIES_URL, headers=member_headers, json=_MANAGE_BODY)
    second = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json={**_MANAGE_BODY, "notes": "Different notes"},
    )
    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "ACTIVITY_NAME_EXISTS"


def test_put_manage_activity_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """PUT manage-activity fields returns 200."""
    created = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json=_MANAGE_BODY,
    )
    activity_id = created.json()["data"]["id"]
    response = marketing_member_client.put(
        f"{ACTIVITIES_URL}/{activity_id}",
        headers=member_headers,
        json={
            "activity_name": "Q4 Newsletter Updated",
            "activity_type": "SMS send",
            "notes": "Text subscribers",
        },
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["activity_name"] == "Q4 Newsletter Updated"
    assert data["activity_type"] == "SMS send"
    assert data["notes"] == "Text subscribers"


def test_put_manage_activity_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """PUT unknown id returns 404."""
    response = marketing_member_client.put(
        f"{ACTIVITIES_URL}/{uuid.uuid4()}",
        headers=member_headers,
        json={
            "activity_name": "Missing",
            "activity_type": "Blog post",
        },
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "ACTIVITY_NOT_FOUND"


def test_delete_manage_activity_204(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """DELETE manage activity returns 204."""
    created = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json={
            "activity_name": "Disposable",
            "activity_type": "Social post",
        },
    )
    activity_id = created.json()["data"]["id"]
    response = marketing_member_client.delete(
        f"{ACTIVITIES_URL}/{activity_id}",
        headers=member_headers,
    )
    assert response.status_code == 204


def test_get_activities_200_authenticated_viewer(
    marketing_member_client: TestClient,
    other_user,
) -> None:
    """Any authenticated user can list activities."""
    headers = {"Authorization": f"Bearer {create_access_token(str(other_user.id))}"}
    response = marketing_member_client.get(ACTIVITIES_URL, headers=headers)
    assert response.status_code == 200
    assert "items" in response.json()["data"]


def test_manage_activity_401(marketing_member_client: TestClient) -> None:
    """Unauthenticated POST returns 401."""
    response = marketing_member_client.post(ACTIVITIES_URL, json=_MANAGE_BODY)
    assert response.status_code == 401