"""Integration tests for manage-activity APIs (CF-300)."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

ACTIVITIES_URL = "/api/v1/marketing-team-member/activities"
EMAIL_PERF_URL = "/api/v1/marketing-team-member/email-performance"
AUDIENCE_URL = "/api/v1/marketing-team-member/audience-breakdown"

EMAIL_ACTIVITY = {
    "activity_name": "September Newsletter",
    "activity_type": "Email send",
    "notes": "Send email to subscribers",
    "email": "marketing@example.com",
}

BLOG_ACTIVITY = {
    "activity_name": "Harvest Blog Post",
    "activity_type": "Blog post",
    "notes": "Publish harvest season content",
}


def test_create_activity_201(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.post(
        ACTIVITIES_URL,
        json=EMAIL_ACTIVITY,
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 201
    data = response.json()["data"]
    assert data["activity_name"] == EMAIL_ACTIVITY["activity_name"]
    assert data["activity_type"] == "Email send"
    assert data["status"] == "active"
    assert data["created_date"]
    assert data["name"] == EMAIL_ACTIVITY["activity_name"]


def test_create_missing_fields_422(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.post(
        ACTIVITIES_URL,
        json={"activity_name": "Incomplete"},
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 422


def test_email_send_requires_email_400(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.post(
        ACTIVITIES_URL,
        json={
            "activity_name": "No Email Field",
            "activity_type": "Email send",
        },
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 400
    assert "detail" in response.json()


def test_duplicate_name_409(marketing_member_client: TestClient) -> None:
    marketing_member_client.post(
        ACTIVITIES_URL,
        json=BLOG_ACTIVITY,
        headers=marketing_member_client.member_headers,
    )
    dup = marketing_member_client.post(
        ACTIVITIES_URL,
        json=BLOG_ACTIVITY,
        headers=marketing_member_client.member_headers,
    )
    assert dup.status_code == 409


def test_list_activities_200(marketing_member_client: TestClient) -> None:
    marketing_member_client.post(
        ACTIVITIES_URL,
        json=BLOG_ACTIVITY,
        headers=marketing_member_client.member_headers,
    )
    response = marketing_member_client.get(
        f"{ACTIVITIES_URL}?page=1&limit=10&search=Harvest",
        headers=marketing_member_client.outsider_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total_count"] >= 1
    assert data["activities"][0]["activity_name"] == BLOG_ACTIVITY["activity_name"]


def test_update_activity_200(marketing_member_client: TestClient) -> None:
    created = marketing_member_client.post(
        ACTIVITIES_URL,
        json=BLOG_ACTIVITY,
        headers=marketing_member_client.member_headers,
    ).json()["data"]
    response = marketing_member_client.put(
        f"{ACTIVITIES_URL}/{created['id']}",
        json={
            "activity_name": "Updated Blog",
            "activity_type": "Blog post",
            "notes": "Updated notes",
        },
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 200
    assert response.json()["data"]["activity_name"] == "Updated Blog"


def test_delete_activity_204(marketing_member_client: TestClient) -> None:
    created = marketing_member_client.post(
        ACTIVITIES_URL,
        json={
            "activity_name": "Delete Me",
            "activity_type": "Social post",
        },
        headers=marketing_member_client.member_headers,
    ).json()["data"]
    response = marketing_member_client.delete(
        f"{ACTIVITIES_URL}/{created['id']}",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 204


def test_update_not_found_404(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.put(
        f"{ACTIVITIES_URL}/{uuid.uuid4()}",
        json={
            "activity_name": "Ghost",
            "activity_type": "Blog post",
        },
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 404


def test_unauthenticated_401(marketing_member_client: TestClient) -> None:
    assert marketing_member_client.get(ACTIVITIES_URL).status_code == 401


def test_forbidden_403(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.post(
        ACTIVITIES_URL,
        json=BLOG_ACTIVITY,
        headers=marketing_member_client.outsider_headers,
    )
    assert response.status_code == 403


def test_email_performance_200(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.get(
        f"{EMAIL_PERF_URL}?year=2023",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 200


def test_audience_breakdown_200(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.get(
        f"{AUDIENCE_URL}?campaign_code=C3-M9-Y26",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 200