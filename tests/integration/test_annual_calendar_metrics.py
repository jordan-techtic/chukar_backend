"""Integration tests for annual calendar metrics and extended contracts."""

import uuid

from fastapi.testclient import TestClient

EVENTS_URL = "/api/v1/marketing-team-member/events"
ACTIVITIES_URL = "/api/v1/marketing-team-member/activities"
EMAIL_PERF_URL = "/api/v1/marketing-team-member/email-performance"
AUDIENCE_URL = "/api/v1/marketing-team-member/audience-breakdown"


def test_get_event_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """GET unknown event id returns 404."""
    response = marketing_member_client.get(
        f"{EVENTS_URL}/{uuid.uuid4()}",
        headers=member_headers,
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "EVENT_NOT_FOUND"


def test_get_activity_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """GET unknown activity id returns 404."""
    response = marketing_member_client.get(
        f"{ACTIVITIES_URL}/{uuid.uuid4()}",
        headers=member_headers,
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "ACTIVITY_NOT_FOUND"


def test_post_event_same_title_different_dates_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Duplicate titles on different start dates are allowed."""
    first = marketing_member_client.post(
        EVENTS_URL,
        headers=member_headers,
        json={
            "title": "Shared Title",
            "start_date": "2023-09-01T00:00:00Z",
            "end_date": "2023-09-01T23:59:59Z",
        },
    )
    second = marketing_member_client.post(
        EVENTS_URL,
        headers=member_headers,
        json={
            "title": "Shared Title",
            "start_date": "2023-09-02T00:00:00Z",
            "end_date": "2023-09-02T23:59:59Z",
        },
    )
    assert first.status_code == 201
    assert second.status_code == 201


def test_post_annual_activity_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Annual calendar title/date contract returns 201."""
    response = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json={
            "title": "Launch Day",
            "date": "2023-09-15T00:00:00Z",
            "description": "Main launch",
        },
    )
    assert response.status_code == 201
    data = response.json()["data"]
    assert data["title"] == "Launch Day"
    assert data["date"].startswith("2023-09-15")
    assert data["campaign_code"]


def test_post_annual_activity_409_duplicate_title(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Duplicate title on the same date returns 409."""
    payload = {
        "title": "Same Day Event",
        "date": "2023-09-20T00:00:00Z",
    }
    first = marketing_member_client.post(ACTIVITIES_URL, headers=member_headers, json=payload)
    second = marketing_member_client.post(ACTIVITIES_URL, headers=member_headers, json=payload)
    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "ACTIVITY_NAME_EXISTS"


def test_post_campaign_activity_409_duplicate_code(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Duplicate campaign_code returns 409."""
    payload = {
        "campaign_code": "C3-M9-Y26",
        "title": "Autumn Push",
        "description": "Sends",
    }
    first = marketing_member_client.post(ACTIVITIES_URL, headers=member_headers, json=payload)
    second = marketing_member_client.post(
        ACTIVITIES_URL,
        headers=member_headers,
        json={**payload, "title": "Different Title"},
    )
    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "ACTIVITY_CAMPAIGN_CODE_EXISTS"


def test_get_email_performance_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Email performance returns 200 with metrics."""
    response = marketing_member_client.get(
        EMAIL_PERF_URL,
        headers=member_headers,
        params={"year": 2023, "campaign_code": "C3-M9-Y26"},
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert "opens" in data and "revenue" in data


def test_get_audience_breakdown_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Audience breakdown returns 200."""
    response = marketing_member_client.get(
        AUDIENCE_URL,
        headers=member_headers,
        params={"campaign_code": "C3-M9-Y26"},
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert "total_recipients" in data


def test_get_audience_breakdown_422_missing_campaign(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Missing campaign_code returns 422."""
    response = marketing_member_client.get(AUDIENCE_URL, headers=member_headers)
    assert response.status_code == 422