"""Integration tests for marketing category APIs."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_create_category_returns_201(marketing_member_client: TestClient) -> None:
    """POST creates category with 201 and expected payload."""
    response = marketing_member_client.post(
        "/api/v1/marketing-team-member/categories",
        headers=marketing_member_client.member_headers,
        json={
            "category_name": "Promotions",
            "description": "Seasonal promotions and offers.",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert body["message"] == "Category created successfully."
    data = body["data"]
    assert data["category_name"] == "Promotions"
    assert data["name"] == "Promotions"
    assert data["description"] == "Seasonal promotions and offers."
    assert data["id"]


def test_create_category_without_description(marketing_member_client: TestClient) -> None:
    """Description is optional."""
    response = marketing_member_client.post(
        "/api/v1/marketing-team-member/categories",
        headers=marketing_member_client.member_headers,
        json={"category_name": "Blog posts"},
    )
    assert response.status_code == 201
    assert response.json()["data"]["description"] is None


def test_create_category_validation_error(marketing_member_client: TestClient) -> None:
    """Empty category_name returns 422 detail."""
    response = marketing_member_client.post(
        "/api/v1/marketing-team-member/categories",
        headers=marketing_member_client.member_headers,
        json={"category_name": "", "description": "x"},
    )
    assert response.status_code == 422
    assert "detail" in response.json()


def test_create_category_duplicate_conflict(marketing_member_client: TestClient) -> None:
    """Duplicate category name returns 409."""
    payload = {"category_name": "Email campaigns", "description": "Newsletter sends"}
    first = marketing_member_client.post(
        "/api/v1/marketing-team-member/categories",
        headers=marketing_member_client.member_headers,
        json=payload,
    )
    assert first.status_code == 201
    second = marketing_member_client.post(
        "/api/v1/marketing-team-member/categories",
        headers=marketing_member_client.member_headers,
        json=payload,
    )
    assert second.status_code == 409
    assert "detail" in second.json()


def test_create_category_unauthenticated_returns_401() -> None:
    """Missing token returns 401."""
    with TestClient(create_app()) as client:
        response = client.post(
            "/api/v1/marketing-team-member/categories",
            json={"category_name": "Social posts"},
        )
    assert response.status_code == 401
    assert "detail" in response.json()


def test_create_category_forbidden_wrong_role(marketing_member_client: TestClient) -> None:
    """Non marketing-team-member receives 403."""
    response = marketing_member_client.post(
        "/api/v1/marketing-team-member/categories",
        headers=marketing_member_client.outsider_headers,
        json={"category_name": "Focuses"},
    )
    assert response.status_code == 403
    assert "detail" in response.json()