"""Integration tests for category APIs."""

import uuid

from fastapi.testclient import TestClient

from app.core.security import create_access_token

CATEGORIES_URL = "/api/v1/marketing-team-member/categories"


def test_post_category_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """POST creates category with 201."""
    response = marketing_member_client.post(
        CATEGORIES_URL,
        headers=member_headers,
        json={
            "category_name": "New Category",
            "description": "This is a new category for marketing activities.",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert body["data"]["category_name"] == "New Category"
    assert body["data"]["name"] == "New Category"
    assert body["data"]["id"]


def test_post_category_422_empty_name(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Empty category name returns 422."""
    response = marketing_member_client.post(
        CATEGORIES_URL,
        headers=member_headers,
        json={"category_name": "", "description": "x"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_post_category_409_duplicate(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Duplicate category name returns 409."""
    payload = {"category_name": "Blog posts", "description": "Content"}
    first = marketing_member_client.post(CATEGORIES_URL, headers=member_headers, json=payload)
    assert first.status_code == 201

    second = marketing_member_client.post(CATEGORIES_URL, headers=member_headers, json=payload)
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "CATEGORY_NAME_EXISTS"


def test_post_category_401(marketing_member_client: TestClient) -> None:
    """Unauthenticated request returns 401."""
    response = marketing_member_client.post(
        CATEGORIES_URL,
        json={"category_name": "Test", "description": "d"},
    )
    assert response.status_code == 401


def test_post_category_403_wrong_role(
    marketing_member_client: TestClient,
    other_user,
) -> None:
    """Non marketing role returns 403."""
    headers = {"Authorization": f"Bearer {create_access_token(str(other_user.id))}"}
    response = marketing_member_client.post(
        CATEGORIES_URL,
        headers=headers,
        json={"category_name": "Forbidden", "description": None},
    )
    assert response.status_code == 403


def test_get_categories_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """GET returns paginated categories."""
    marketing_member_client.post(
        CATEGORIES_URL,
        headers=member_headers,
        json={"category_name": "Email Campaigns", "description": "Email"},
    )
    response = marketing_member_client.get(CATEGORIES_URL, headers=member_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total_count"] >= 1
    assert data["page"] == 1
    assert data["items"][0]["status"] == "active"
    assert "created_date" in data["items"][0]


def test_get_categories_search(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """GET search filters categories."""
    marketing_member_client.post(
        CATEGORIES_URL,
        headers=member_headers,
        json={"category_name": "SMS Sends", "description": "Text promos"},
    )
    marketing_member_client.post(
        CATEGORIES_URL,
        headers=member_headers,
        json={"category_name": "Blog posts", "description": "Content"},
    )
    response = marketing_member_client.get(
        CATEGORIES_URL,
        headers=member_headers,
        params={"search": "SMS"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["total_count"] == 1


def test_get_categories_422_invalid_limit(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Invalid limit returns 422."""
    response = marketing_member_client.get(
        f"{CATEGORIES_URL}?limit=101",
        headers=member_headers,
    )
    assert response.status_code == 422


def test_get_categories_401(marketing_member_client: TestClient) -> None:
    """Unauthenticated GET returns 401."""
    assert marketing_member_client.get(CATEGORIES_URL).status_code == 401


def test_put_category_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """PUT updates category."""
    created = marketing_member_client.post(
        CATEGORIES_URL,
        headers=member_headers,
        json={"category_name": "Seasonal", "description": "Old"},
    )
    category_id = created.json()["data"]["id"]
    response = marketing_member_client.put(
        f"{CATEGORIES_URL}/{category_id}",
        headers=member_headers,
        json={
            "category_name": "Seasonal Focus",
            "description": "Product and seasonal campaign focuses",
        },
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["category_name"] == "Seasonal Focus"
    assert data["title"] == "Seasonal Focus"


def test_put_category_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """PUT unknown id returns 404."""
    response = marketing_member_client.put(
        f"{CATEGORIES_URL}/{uuid.uuid4()}",
        headers=member_headers,
        json={"category_name": "Missing", "description": None},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "CATEGORY_NOT_FOUND"


def test_put_category_403_wrong_role(
    marketing_member_client: TestClient,
    other_user,
) -> None:
    """PUT wrong role returns 403."""
    headers = {"Authorization": f"Bearer {create_access_token(str(other_user.id))}"}
    response = marketing_member_client.put(
        f"{CATEGORIES_URL}/{uuid.uuid4()}",
        headers=headers,
        json={"category_name": "X", "description": None},
    )
    assert response.status_code == 403


def test_delete_category_204(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """DELETE returns 204."""
    created = marketing_member_client.post(
        CATEGORIES_URL,
        headers=member_headers,
        json={"category_name": "Disposable", "description": "temp"},
    )
    category_id = created.json()["data"]["id"]
    response = marketing_member_client.delete(
        f"{CATEGORIES_URL}/{category_id}",
        headers=member_headers,
    )
    assert response.status_code == 204


def test_delete_category_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """DELETE unknown id returns 404."""
    response = marketing_member_client.delete(
        f"{CATEGORIES_URL}/{uuid.uuid4()}",
        headers=member_headers,
    )
    assert response.status_code == 404