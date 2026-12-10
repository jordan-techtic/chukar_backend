"""Integration tests for marketing social post APIs (CF-314)."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

SOCIAL_POSTS_URL = "/api/v1/marketing-team-member/social-posts"

VALID_PAYLOAD = {
    "title": "Great Prosser Balloon Rally",
    "content": "Join us for the Great Prosser Balloon Rally!",
    "event_date": "2023-09-01T00:00:00Z",
    "image_url": "https://example.com/image.jpg",
}


def test_create_social_post_201(marketing_member_client: TestClient) -> None:
    """POST creates social post and returns 201."""
    response = marketing_member_client.post(
        SOCIAL_POSTS_URL,
        json=VALID_PAYLOAD,
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    data = body["data"]
    assert data["title"] == VALID_PAYLOAD["title"]
    assert data["content"] == VALID_PAYLOAD["content"]
    assert data["description"] == VALID_PAYLOAD["content"]
    assert data["event_date"] == VALID_PAYLOAD["event_date"]
    assert data["image_url"] == VALID_PAYLOAD["image_url"]
    assert data["image"] == VALID_PAYLOAD["image_url"]
    assert data["link"] == VALID_PAYLOAD["image_url"]
    assert data["id"]


def test_get_social_post_200(marketing_member_client: TestClient) -> None:
    """GET by id returns 200 with post details."""
    created = marketing_member_client.post(
        SOCIAL_POSTS_URL,
        json=VALID_PAYLOAD,
        headers=marketing_member_client.member_headers,
    ).json()["data"]
    post_id = created["id"]

    response = marketing_member_client.get(
        f"{SOCIAL_POSTS_URL}/{post_id}",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["id"] == post_id
    assert data["title"] == VALID_PAYLOAD["title"]


def test_update_social_post_200(marketing_member_client: TestClient) -> None:
    """PUT updates social post and returns 200."""
    created = marketing_member_client.post(
        SOCIAL_POSTS_URL,
        json=VALID_PAYLOAD,
        headers=marketing_member_client.member_headers,
    ).json()["data"]
    post_id = created["id"]

    updated_payload = {
        **VALID_PAYLOAD,
        "title": "Updated Rally Title",
        "content": "Updated content for the rally.",
    }
    response = marketing_member_client.put(
        f"{SOCIAL_POSTS_URL}/{post_id}",
        json=updated_payload,
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["title"] == "Updated Rally Title"
    assert data["content"] == "Updated content for the rally."


def test_delete_social_post_204(marketing_member_client: TestClient) -> None:
    """DELETE returns 204 empty body."""
    created = marketing_member_client.post(
        SOCIAL_POSTS_URL,
        json=VALID_PAYLOAD,
        headers=marketing_member_client.member_headers,
    ).json()["data"]
    post_id = created["id"]

    deleted = marketing_member_client.delete(
        f"{SOCIAL_POSTS_URL}/{post_id}",
        headers=marketing_member_client.member_headers,
    )
    assert deleted.status_code == 204
    assert deleted.content == b""

    missing = marketing_member_client.get(
        f"{SOCIAL_POSTS_URL}/{post_id}",
        headers=marketing_member_client.member_headers,
    )
    assert missing.status_code == 404


def test_invalid_input_422(marketing_member_client: TestClient) -> None:
    """Invalid fields return 422 with detail."""
    response = marketing_member_client.post(
        SOCIAL_POSTS_URL,
        json={
            "title": "",
            "content": "Body",
            "event_date": "not-a-date",
        },
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 422
    assert "detail" in response.json()


def test_unauthenticated_401(marketing_member_client: TestClient) -> None:
    """Requests without token return 401."""
    response = marketing_member_client.get(SOCIAL_POSTS_URL + f"/{uuid.uuid4()}")
    assert response.status_code == 401
    assert "detail" in response.json()


def test_not_found_404(marketing_member_client: TestClient) -> None:
    """Unknown id returns 404."""
    response = marketing_member_client.get(
        f"{SOCIAL_POSTS_URL}/{uuid.uuid4()}",
        headers=marketing_member_client.member_headers,
    )
    assert response.status_code == 404
    assert "detail" in response.json()


def test_authenticated_viewer_can_crud(marketing_member_client: TestClient) -> None:
    """Any authenticated user may access social post endpoints."""
    response = marketing_member_client.post(
        SOCIAL_POSTS_URL,
        json=VALID_PAYLOAD,
        headers=marketing_member_client.outsider_headers,
    )
    assert response.status_code == 201