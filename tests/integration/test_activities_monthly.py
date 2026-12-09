"""Integration tests for monthly-calendar activity CRUD."""

import uuid

from fastapi.testclient import TestClient

from app.main import create_app

_MONTHLY = {
    "name": "Great Prosser Balloon Rally",
    "date_range": "Sep 1 - 30",
    "description": "A fun balloon rally event.",
}


def test_list_activities_paginated(marketing_member_client: TestClient) -> None:
    """GET returns paginated activities."""
    marketing_member_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=marketing_member_client.member_headers,
        json=_MONTHLY,
    )
    response = marketing_member_client.get(
        "/api/v1/marketing-team-member/activities?page=1&limit=10&sort=name",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total_count"] >= 1
    assert data["has_next"] is False or data["has_next"] is True


def test_create_monthly_activity_201(marketing_member_client: TestClient) -> None:
    """POST monthly payload returns 201."""
    response = marketing_member_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=marketing_member_client.member_headers,
        json={"name": "Campaign Kickoff Prep", "date_range": "Sep 14 - 30"},
    )
    assert response.status_code == 201
    body = response.json()["data"]
    assert body["name"] == "Campaign Kickoff Prep"
    assert body["date_range"] == "Sep 14 - 30"


def test_create_monthly_validation_422(marketing_member_client: TestClient) -> None:
    """Missing required fields returns 422."""
    response = marketing_member_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=marketing_member_client.member_headers,
        json={"name": "Only name"},
    )
    assert response.status_code == 422


def test_create_monthly_duplicate_409(marketing_member_client: TestClient) -> None:
    """Duplicate name returns 409."""
    marketing_member_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=marketing_member_client.member_headers,
        json=_MONTHLY,
    )
    dup = marketing_member_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=marketing_member_client.member_headers,
        json=_MONTHLY,
    )
    assert dup.status_code == 409


def test_update_activity_200(marketing_member_client: TestClient) -> None:
    """PUT updates activity."""
    created = marketing_member_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=marketing_member_client.member_headers,
        json={"name": "Budget Reallocation", "date_range": "Sep 1 - 13"},
    )
    activity_id = created.json()["data"]["id"]
    response = marketing_member_client.put(
        f"/api/v1/marketing-team-member/activities/{activity_id}",
        headers=marketing_member_client.member_headers,
        json={
            "name": "Budget Reallocation",
            "date_range": "Sep 1 - 30",
            "description": "Updated description",
        },
    )
    assert response.status_code == 200
    assert response.json()["data"]["date_range"] == "Sep 1 - 30"


def test_delete_activity_204(marketing_member_client: TestClient) -> None:
    """DELETE removes activity."""
    created = marketing_member_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=marketing_member_client.member_headers,
        json={"name": "Temp Activity", "date_range": "Oct 1 - 5"},
    )
    activity_id = created.json()["data"]["id"]
    response = marketing_member_client.delete(
        f"/api/v1/marketing-team-member/activities/{activity_id}",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 204


def test_update_missing_activity_404(marketing_member_client: TestClient) -> None:
    """Unknown id returns 404."""
    response = marketing_member_client.put(
        f"/api/v1/marketing-team-member/activities/{uuid.uuid4()}",
        headers=marketing_member_client.member_headers,
        json={"name": "X", "date_range": "Sep 1 - 2"},
    )
    assert response.status_code == 404


def test_list_unauthenticated_401() -> None:
    """GET without token returns 401."""
    with TestClient(create_app()) as client:
        response = client.get("/api/v1/marketing-team-member/activities")
    assert response.status_code == 401