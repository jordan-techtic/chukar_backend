"""Pagination integration tests for collection endpoints (CF-308, CF-311, CF-324)."""

from fastapi.testclient import TestClient

ACTIVITIES = "/api/v1/marketing-team-member/activities"
EVENTS = "/api/v1/marketing-team-member/events"
HOLIDAYS = "/api/v1/marketing-team-member/holidays"
CALENDAR = "/api/v1/marketing-team-member/calendar"
NOTES = "/api/v1/marketing-team-member/calendar/notes"

_NOTE_BODY = {"title": "Paginated note", "content": "Calendar feed item for filter test."}


def _seed_activities(client: TestClient, headers: dict[str, str], count: int) -> None:
    """Create multiple calendar-contract activities for pagination tests."""
    for i in range(count):
        client.post(
            ACTIVITIES,
            headers=headers,
            json={
                "name": f"Activity {i:02d}",
                "date_range": "Sep 1 - 30",
                "description": f"Desc {i}",
            },
        )


def test_activities_pagination_defaults_and_last_page(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-311: default page/limit, page past end returns empty items with stable total."""
    _seed_activities(marketing_member_client, member_headers, 3)
    first = marketing_member_client.get(ACTIVITIES, headers=member_headers)
    assert first.status_code == 200
    data = first.json()["data"]
    assert data["page"] == 1
    assert data["limit"] == 20
    assert data["total_count"] == 3
    assert len(data["activities"]) == 3

    past = marketing_member_client.get(
        ACTIVITIES,
        headers=member_headers,
        params={"page": 99, "limit": 2},
    )
    assert past.status_code == 200
    body = past.json()["data"]
    assert body["total_count"] == 3
    assert body["activities"] == []
    assert body["has_next"] is False
    assert body["has_previous"] is True


def test_activities_pagination_invalid_limit_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-311: limit=0 and limit above max return 422."""
    assert (
        marketing_member_client.get(
            ACTIVITIES,
            headers=member_headers,
            params={"limit": 0},
        ).status_code
        == 422
    )
    assert (
        marketing_member_client.get(
            ACTIVITIES,
            headers=member_headers,
            params={"limit": 101},
        ).status_code
        == 422
    )


def test_holidays_pagination_search(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-324: GET holidays supports pagination and search."""
    for name in ("Alpha Day", "Beta Day"):
        marketing_member_client.post(
            HOLIDAYS,
            headers=member_headers,
            json={
                "holiday_name": name,
                "start_date": "2026-01-01",
                "end_date": "2026-01-01",
            },
        )
    resp = marketing_member_client.get(
        HOLIDAYS,
        headers=member_headers,
        params={"search": "Alpha", "page": 1, "limit": 10},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["total_count"] == 1
    assert data["holidays"][0]["holiday_name"] == "Alpha Day"


def test_calendar_pagination_and_filters(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-308: calendar list supports pagination and ISO date filters."""
    marketing_member_client.post(
        NOTES,
        headers=member_headers,
        json=_NOTE_BODY,
    )
    resp = marketing_member_client.get(
        CALENDAR,
        headers=member_headers,
        params={
            "page": 1,
            "limit": 5,
            "start_date": "2020-01-01T00:00:00Z",
            "end_date": "2030-12-31T23:59:59Z",
        },
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["limit"] == 5
    assert data["total_count"] >= 1


def test_events_pagination_limit_max(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-308: events list rejects limit above 100 with 422."""
    assert (
        marketing_member_client.get(
            EVENTS,
            headers=member_headers,
            params={"limit": 200},
        ).status_code
        == 422
    )
