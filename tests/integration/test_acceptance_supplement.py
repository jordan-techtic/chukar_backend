"""Additional integration tests for acceptance criteria gaps (CF-313 pagination/auth)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from jose import jwt

from app.core.config import get_settings

ACTIVITIES_URL = "/api/v1/marketing-team-member/activities"
EVENTS_URL = "/api/v1/marketing-team-member/events"
NOTES_URL = "/api/v1/marketing-team-member/notes"
USERS_URL = "/api/v1/marketing-team-member/users"
CATEGORIES_URL = "/api/v1/marketing-team-member/categories"
HOLIDAYS_URL = "/api/v1/marketing-team-member/holidays"
AUDIENCE_URL = "/api/v1/marketing-team-member/audience-breakdown"

BLOG_ACTIVITY = {
    "activity_name": "Harvest Blog Post",
    "activity_type": "Blog post",
    "notes": "Publish harvest season content",
}

EVENT_PAYLOAD = {
    "title": "Great Prosser Balloon Rally",
    "start_date": "2023-09-01T00:00:00Z",
    "end_date": "2023-09-30T00:00:00Z",
    "description": "Annual rally coverage.",
    "campaign_code": "C3-M9-Y26",
    "cost": 1500,
    "email": "events@example.com",
}


def test_get_activity_not_found_404(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.get(
        f"{ACTIVITIES_URL}/{uuid.uuid4()}",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 404
    assert "detail" in response.json()


def test_get_event_by_id_200_and_404(marketing_member_client: TestClient) -> None:
    created = marketing_member_client.post(
        EVENTS_URL,
        json=EVENT_PAYLOAD,
        headers=marketing_member_client.member_headers,
    )
    assert created.status_code == 201
    event_id = created.json()["data"]["id"]
    ok = marketing_member_client.get(
        f"{EVENTS_URL}/{event_id}",
        headers=marketing_member_client.member_headers,
    )
    assert ok.status_code == 200
    assert ok.json()["data"]["id"] == event_id

    missing = marketing_member_client.get(
        f"{EVENTS_URL}/{uuid.uuid4()}",
        headers=marketing_member_client.member_headers,
    )
    assert missing.status_code == 404
    assert "detail" in missing.json()


def test_duplicate_campaign_code_409(marketing_member_client: TestClient) -> None:
    payload = {
        **BLOG_ACTIVITY,
        "activity_name": "Campaign Activity One",
        "campaign_code": "DUP-CODE-001",
    }
    first = marketing_member_client.post(
        ACTIVITIES_URL,
        json=payload,
        headers=marketing_member_client.member_headers,
    )
    assert first.status_code == 201
    second = marketing_member_client.post(
        ACTIVITIES_URL,
        json={**payload, "activity_name": "Campaign Activity Two"},
        headers=marketing_member_client.member_headers,
    )
    assert second.status_code == 409
    assert "detail" in second.json()


def test_audience_breakdown_missing_campaign_code_422(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.get(
        AUDIENCE_URL,
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 422
    assert "detail" in response.json()


def test_inactive_user_token_401(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.get(NOTES_URL, headers=marketing_member_client.inactive_headers)
    assert response.status_code == 401
    assert "detail" in response.json()


def test_expired_token_401(marketing_member_client: TestClient) -> None:
    settings = get_settings()
    expired = datetime.now(UTC) - timedelta(minutes=5)
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "exp": expired},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    response = marketing_member_client.get(
        NOTES_URL,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 401


@pytest.mark.parametrize(
    "path",
    [
        NOTES_URL,
        ACTIVITIES_URL,
        EVENTS_URL,
        CATEGORIES_URL,
        HOLIDAYS_URL,
        USERS_URL,
    ],
)
def test_list_limit_over_max_422(marketing_member_client: TestClient, path: str) -> None:
    response = marketing_member_client.get(
        f"{path}?page=1&limit=101",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 422


def test_notes_pagination_page_past_end(marketing_member_client: TestClient) -> None:
    for idx in range(3):
        marketing_member_client.post(
            NOTES_URL,
            json={"title": f"Paginated {idx}", "description": "Body"},
            headers=marketing_member_client.member_headers,
        )
    response = marketing_member_client.get(
        f"{NOTES_URL}?page=99&limit=20",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["notes"] == [] or len(data["notes"]) == 0
    assert data["total_count"] >= 3
    assert data["has_next"] is False


def test_notes_limit_zero_422(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.get(
        f"{NOTES_URL}?page=1&limit=0",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 422


def test_activities_unicode_name_201(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.post(
        ACTIVITIES_URL,
        json={
            "activity_name": "Café naïve — 日本語",
            "activity_type": "Blog post",
        },
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 201
    assert response.json()["data"]["activity_name"].startswith("Café")


def test_delete_activity_not_found_404(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.delete(
        f"{ACTIVITIES_URL}/{uuid.uuid4()}",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 404
