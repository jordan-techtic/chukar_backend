"""
Regressions for the calendar/audit/metrics brief:

- a date-only ``end_date`` includes the whole day (10:00 on the end day is returned)
  in the calendar feed, the events list and the audit log list;
- LIKE wildcards in ``search`` are matched literally; search is capped at 100 chars;
- mutations write SUCCESS audit rows in the same transaction, failures write FAILED;
- metrics endpoints answer 200 with nulls + ``data_source_status`` when Klaviyo is
  not configured or failing;
- event ``cost`` is bounded (max 12 digits, 2 decimal places).
"""

from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clients.errors import IntegrationHTTPError, IntegrationNotConfigured
from app.models.audit_log import AuditLog
from app.models.user import User

BASE = "/api/v1/marketing-team-member"
EVENTS_URL = f"{BASE}/events"
CALENDAR_URL = f"{BASE}/calendar"
AUDIT_LOGS_URL = f"{BASE}/audit-logs"
CATEGORIES_URL = f"{BASE}/categories"
EMAIL_PERF_URL = f"{BASE}/email-performance"
AUDIENCE_URL = f"{BASE}/audience-breakdown"


def _create_event(
    client: TestClient, headers: dict[str, str], title: str, start: str, end: str, **extra
) -> dict:  # type: ignore[no-untyped-def]
    response = client.post(
        EVENTS_URL,
        headers=headers,
        json={"title": title, "start_date": start, "end_date": end, **extra},
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


# ---------------------------------------------------------------- date bounds


def test_events_date_only_end_includes_10am_event_on_end_day(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    _create_event(
        marketing_member_client,
        member_headers,
        "End day morning",
        "2023-09-30T10:00:00Z",
        "2023-09-30T11:00:00Z",
    )
    _create_event(
        marketing_member_client,
        member_headers,
        "Next day",
        "2023-10-01T00:00:00Z",
        "2023-10-01T01:00:00Z",
    )
    response = marketing_member_client.get(
        EVENTS_URL,
        headers=member_headers,
        params={"start_date": "2023-09-01", "end_date": "2023-09-30"},
    )
    assert response.status_code == 200
    titles = [event["title"] for event in response.json()["data"]["events"]]
    assert titles == ["End day morning"]


def test_calendar_feed_date_only_end_includes_10am_event_on_end_day(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    _create_event(
        marketing_member_client,
        member_headers,
        "Feed end day",
        "2023-09-30T10:00:00Z",
        "2023-09-30T11:00:00Z",
    )
    _create_event(
        marketing_member_client,
        member_headers,
        "Feed next day",
        "2023-10-01T10:00:00Z",
        "2023-10-01T11:00:00Z",
    )
    response = marketing_member_client.get(
        CALENDAR_URL,
        headers=member_headers,
        params={"view": "feed", "start_date": "2023-09-01", "end_date": "2023-09-30"},
    )
    assert response.status_code == 200
    data = response.json()["data"]
    titles = [item["title"] for item in data["events"] if item["item_type"] == "event"]
    assert titles == ["Feed end day"]


def test_audit_logs_date_only_end_includes_10am_entry_on_end_day(
    api_db_client: TestClient,
    member_headers: dict[str, str],
    marketing_session: Session,
    regular_user: User,
) -> None:
    for action, ts in (
        ("on end day", datetime(2023, 9, 30, 10, 0, tzinfo=UTC)),
        ("next day", datetime(2023, 10, 1, 0, 0, tzinfo=UTC)),
    ):
        entry = AuditLog(
            user_id=regular_user.id,
            action=action,
            action_type="Update",
            status="SUCCESS",
            system="marketing-calendar",
        )
        entry.created_at = ts
        entry.updated_at = ts
        marketing_session.add(entry)
    marketing_session.commit()

    response = api_db_client.get(
        AUDIT_LOGS_URL,
        headers=member_headers,
        params={"start_date": "2023-09-01", "end_date": "2023-09-30"},
    )
    assert response.status_code == 200
    actions = [row["action"] for row in response.json()["data"]["logs"]]
    assert actions == ["on end day"]


# ---------------------------------------------------------------- search


def test_event_search_escapes_like_wildcards(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    _create_event(
        marketing_member_client,
        member_headers,
        "Save 50% today",
        "2023-09-10T10:00:00Z",
        "2023-09-10T11:00:00Z",
    )
    _create_event(
        marketing_member_client,
        member_headers,
        "Save 500 dollars",
        "2023-09-11T10:00:00Z",
        "2023-09-11T11:00:00Z",
    )
    response = marketing_member_client.get(
        EVENTS_URL, headers=member_headers, params={"search": "50%"}
    )
    assert response.status_code == 200
    assert [e["title"] for e in response.json()["data"]["events"]] == ["Save 50% today"]

    underscore = marketing_member_client.get(
        EVENTS_URL, headers=member_headers, params={"search": "Save_5"}
    )
    assert underscore.status_code == 200
    assert underscore.json()["data"]["events"] == []


def test_search_longer_than_100_chars_is_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    for url in (EVENTS_URL, CALENDAR_URL):
        response = marketing_member_client.get(
            url, headers=member_headers, params={"search": "x" * 101}
        )
        assert response.status_code == 422, url


# ---------------------------------------------------------------- event cost


def test_event_cost_precision_is_bounded(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    body = {
        "title": "Costly",
        "start_date": "2023-09-01T10:00:00Z",
        "end_date": "2023-09-01T11:00:00Z",
    }
    too_many_digits = marketing_member_client.post(
        EVENTS_URL, headers=member_headers, json={**body, "cost": "12345678901.00"}
    )
    assert too_many_digits.status_code == 422
    too_many_decimals = marketing_member_client.post(
        EVENTS_URL, headers=member_headers, json={**body, "cost": "10.123"}
    )
    assert too_many_decimals.status_code == 422
    ok = marketing_member_client.post(
        EVENTS_URL, headers=member_headers, json={**body, "cost": "9999999999.99"}
    )
    assert ok.status_code == 201, ok.text


# ---------------------------------------------------------------- audit writes


def test_category_mutations_are_audited_success_and_failed(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    marketing_session: Session,
    regular_user: User,
) -> None:
    payload = {"category_name": "Audited Category", "description": "d"}
    created = marketing_member_client.post(CATEGORIES_URL, headers=member_headers, json=payload)
    assert created.status_code == 201
    duplicate = marketing_member_client.post(CATEGORIES_URL, headers=member_headers, json=payload)
    assert duplicate.status_code == 409

    marketing_session.expire_all()
    rows = marketing_session.scalars(
        select(AuditLog).where(AuditLog.action_type == "Create").order_by(AuditLog.created_at)
    ).all()
    statuses = [(row.status, row.user_id) for row in rows]
    assert ("SUCCESS", regular_user.id) in statuses
    assert ("FAILED", regular_user.id) in statuses
    success = next(row for row in rows if row.status == "SUCCESS")
    assert "Audited Category" in success.action


def test_event_create_and_delete_are_audited(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    marketing_session: Session,
) -> None:
    event = _create_event(
        marketing_member_client,
        member_headers,
        "Audited Event",
        "2023-09-05T10:00:00Z",
        "2023-09-05T11:00:00Z",
    )
    deleted = marketing_member_client.delete(f"{EVENTS_URL}/{event['id']}", headers=member_headers)
    assert deleted.status_code in (200, 204)

    marketing_session.expire_all()
    rows = marketing_session.scalars(select(AuditLog)).all()
    types = {(row.action_type, row.status) for row in rows if "Audited Event" in row.action}
    assert ("Create", "SUCCESS") in types
    assert ("Delete", "SUCCESS") in types


# ---------------------------------------------------------------- metrics


def test_metrics_not_configured_returns_200_with_nulls(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    mocker,  # type: ignore[no-untyped-def]
) -> None:
    mocker.patch(
        "app.clients.klaviyo_client.KlaviyoClient.fetch_email_performance",
        side_effect=IntegrationNotConfigured("klaviyo", "KLAVIYO_API_KEY"),
    )
    mocker.patch(
        "app.clients.klaviyo_client.KlaviyoClient.fetch_audience_breakdown",
        side_effect=IntegrationHTTPError("klaviyo", 503, "down"),
    )
    perf = marketing_member_client.get(
        EMAIL_PERF_URL, headers=member_headers, params={"year": 2023}
    )
    assert perf.status_code == 200
    perf_data = perf.json()["data"]
    assert perf_data["data_source_status"] == "not_configured"
    assert perf_data["opens"] is None and perf_data["revenue"] is None

    audience = marketing_member_client.get(
        AUDIENCE_URL, headers=member_headers, params={"campaign_code": "C1"}
    )
    assert audience.status_code == 200
    audience_data = audience.json()["data"]
    assert audience_data["data_source_status"] == "error"
    assert audience_data["total_recipients"] is None
