"""Integration tests for category APIs."""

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