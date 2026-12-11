"""Integration tests for social post APIs (CF-314)."""

import uuid

from fastapi.testclient import TestClient

POSTS_URL = "/api/v1/marketing-team-member/social-posts"

_CREATE_BODY = {
    "title": "Great Prosser Balloon Rally",
    "content": "Join us for the Great Prosser Balloon Rally!",
    "event_date": "2023-09-01T00:00:00Z",
    "image_url": "https://example.com/image.jpg",
}


def test_post_social_post_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """POST creates social post with 201."""
    response = marketing_member_client.post(
        POSTS_URL,
        headers=member_headers,
        json=_CREATE_BODY,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    data = body["data"]
    assert data["title"] == _CREATE_BODY["title"]
    assert data["content"] == _CREATE_BODY["content"]
    assert data["description"] == _CREATE_BODY["content"]
    assert data["image_url"] == _CREATE_BODY["image_url"]
    assert data["image"] == _CREATE_BODY["image_url"]
    assert data["id"]


def test_get_social_post_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """GET returns social post detail."""
    created = marketing_member_client.post(
        POSTS_URL,
        headers=member_headers,
        json=_CREATE_BODY,
    )
    post_id = created.json()["data"]["id"]
    response = marketing_member_client.get(f"{POSTS_URL}/{post_id}", headers=member_headers)
    assert response.status_code == 200
    assert response.json()["data"]["id"] == post_id


def test_get_social_post_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Unknown id returns 404."""
    response = marketing_member_client.get(
        f"{POSTS_URL}/{uuid.uuid4()}",
        headers=member_headers,
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "SOCIAL_POST_NOT_FOUND"
    assert "detail" in response.json()


def test_put_social_post_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """PUT updates social post."""
    created = marketing_member_client.post(
        POSTS_URL,
        headers=member_headers,
        json=_CREATE_BODY,
    )
    post_id = created.json()["data"]["id"]
    response = marketing_member_client.put(
        f"{POSTS_URL}/{post_id}",
        headers=member_headers,
        json={
            "title": "Updated Title",
            "content": "Updated content",
            "event_date": "2023-09-02T00:00:00Z",
        },
    )
    assert response.status_code == 200
    assert response.json()["data"]["title"] == "Updated Title"


def test_delete_social_post_204(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """DELETE removes social post."""
    created = marketing_member_client.post(
        POSTS_URL,
        headers=member_headers,
        json=_CREATE_BODY,
    )
    post_id = created.json()["data"]["id"]
    response = marketing_member_client.delete(f"{POSTS_URL}/{post_id}", headers=member_headers)
    assert response.status_code == 204
    follow_up = marketing_member_client.get(f"{POSTS_URL}/{post_id}", headers=member_headers)
    assert follow_up.status_code == 404


def test_post_social_post_422_invalid_input(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Invalid input returns 422 with validation details."""
    response = marketing_member_client.post(
        POSTS_URL,
        headers=member_headers,
        json={**_CREATE_BODY, "event_date": "not-iso"},
    )
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["detail"]


def test_social_posts_401_unauthenticated(marketing_member_client: TestClient) -> None:
    """Unauthenticated requests return 401."""
    response = marketing_member_client.get(f"{POSTS_URL}/{uuid.uuid4()}")
    assert response.status_code == 401
    assert "detail" in response.json()