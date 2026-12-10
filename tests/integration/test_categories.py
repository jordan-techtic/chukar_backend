"""Integration tests for marketing categories (CF-303)."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

CATEGORIES_URL = "/api/v1/marketing-team-member/categories"

CATEGORY_PAYLOAD = {
    "category_name": "Email Campaigns",
    "description": "Campaigns for email marketing",
}


def test_list_categories_200(marketing_member_client: TestClient) -> None:
    marketing_member_client.post(
        CATEGORIES_URL,
        json=CATEGORY_PAYLOAD,
        headers=marketing_member_client.member_headers,
    )
    response = marketing_member_client.get(
        f"{CATEGORIES_URL}?page=1&limit=10&search=Email",
        headers=marketing_member_client.outsider_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total_count"] >= 1
    assert data["categories"][0]["category_name"] == CATEGORY_PAYLOAD["category_name"]
    assert data["categories"][0]["status"] == "active"
    assert data["categories"][0]["created_date"]


def test_create_category_201(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.post(
        CATEGORIES_URL,
        json=CATEGORY_PAYLOAD,
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 201
    data = response.json()["data"]
    assert data["title"] == CATEGORY_PAYLOAD["category_name"]
    assert data["name"] == CATEGORY_PAYLOAD["category_name"]


def test_create_missing_name_422(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.post(
        CATEGORIES_URL,
        json={"category_name": ""},
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 422


def test_duplicate_name_409(marketing_member_client: TestClient) -> None:
    marketing_member_client.post(
        CATEGORIES_URL,
        json=CATEGORY_PAYLOAD,
        headers=marketing_member_client.member_headers,
    )
    dup = marketing_member_client.post(
        CATEGORIES_URL,
        json=CATEGORY_PAYLOAD,
        headers=marketing_member_client.member_headers,
    )
    assert dup.status_code == 409


def test_update_category_200(marketing_member_client: TestClient) -> None:
    created = marketing_member_client.post(
        CATEGORIES_URL,
        json={"category_name": "Blog Posts", "description": "Content"},
        headers=marketing_member_client.member_headers,
    ).json()["data"]
    response = marketing_member_client.put(
        f"{CATEGORIES_URL}/{created['id']}",
        json={"category_name": "Blog Content", "description": "Updated"},
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 200
    assert response.json()["data"]["category_name"] == "Blog Content"


def test_delete_category_204(marketing_member_client: TestClient) -> None:
    created = marketing_member_client.post(
        CATEGORIES_URL,
        json={"category_name": "Seasonal Promotions"},
        headers=marketing_member_client.member_headers,
    ).json()["data"]
    response = marketing_member_client.delete(
        f"{CATEGORIES_URL}/{created['id']}",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 204


def test_update_not_found_404(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.put(
        f"{CATEGORIES_URL}/{uuid.uuid4()}",
        json={"category_name": "Missing"},
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 404


def test_delete_not_found_404(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.delete(
        f"{CATEGORIES_URL}/{uuid.uuid4()}",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 404


def test_unauthenticated_401(marketing_member_client: TestClient) -> None:
    assert marketing_member_client.get(CATEGORIES_URL).status_code == 401


def test_forbidden_403(marketing_member_client: TestClient) -> None:
    response = marketing_member_client.post(
        CATEGORIES_URL,
        json=CATEGORY_PAYLOAD,
        headers=marketing_member_client.outsider_headers,
    )
    assert response.status_code == 403