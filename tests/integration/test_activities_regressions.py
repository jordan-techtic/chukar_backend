"""Regression tests for activity API bugs (CF-311 / CF-313 / CF-315 / CF-318)."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.activity_type import ActivityType

ACTIVITIES = "/api/v1/marketing-team-member/activities"


def _post(client: TestClient, headers: dict[str, str], body: dict) -> object:
    return client.post(ACTIVITIES, headers=headers, json=body)


def _list_ok(client: TestClient, headers: dict[str, str]) -> dict:
    response = client.get(ACTIVITIES, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]


# --- 1. Stored data must never break GET (request limits vs response/DB limits) ---


def test_manage_notes_over_500_chars_still_listable(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Notes up to 2000 chars are accepted and GET /activities keeps returning 200."""
    notes = "n" * 1500
    created = _post(
        marketing_member_client,
        member_headers,
        {"activity_name": "Long Notes", "activity_type": "Email send", "notes": notes},
    )
    assert created.status_code == 201, created.text
    data = _list_ok(marketing_member_client, member_headers)
    assert data["activities"][0]["notes"] == notes
    detail = marketing_member_client.get(
        f"{ACTIVITIES}/{created.json()['data']['id']}", headers=member_headers
    )
    assert detail.status_code == 200


def test_get_list_tolerates_legacy_rows_exceeding_old_dto_limits(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    marketing_session: Session,
) -> None:
    """Stored rows beyond the OLD response-DTO limits must not 500 the list or detail.

    Values fit the DB columns (so the row is valid on Postgres as well as SQLite) but
    exceed what the old response DTO allowed: ``description`` was capped at 500 chars
    in the response model while the column is ``Text``. Every string column is filled
    to its exact DB maximum.
    """
    description = "d" * 3000
    row = Activity(
        activity_name="a" * 120,
        date_range="2026-01-01",
        event_title="t" * 100,
        event_subtitle="s" * 100,
        activity_type="Event",
        description=description,
        end_date=date(2026, 1, 1),
        is_active=True,
    )
    marketing_session.add(row)
    marketing_session.commit()
    data = _list_ok(marketing_member_client, member_headers)
    assert data["total_count"] == 1
    item = data["activities"][0]
    assert item["description"] == description
    assert item["activity_name"] == "a" * 120
    assert item["event_title"] == "t" * 100
    detail = marketing_member_client.get(f"{ACTIVITIES}/{row.id}", headers=member_headers)
    assert detail.status_code == 200, detail.text
    assert detail.json()["data"]["description"] == description


def test_calendar_name_over_100_without_event_title_is_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """A 110-char name would overflow event_title (100): reject instead of saving."""
    response = _post(
        marketing_member_client,
        member_headers,
        {"name": "x" * 110, "date_range": "Sep 1 - 30"},
    )
    assert response.status_code == 422
    _list_ok(marketing_member_client, member_headers)


def test_calendar_name_over_100_with_explicit_event_title_is_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """A 101-120 char name is fine when a separate event_title fits the column."""
    response = _post(
        marketing_member_client,
        member_headers,
        {"name": "x" * 115, "date_range": "Sep 1 - 30", "event_title": "Short title"},
    )
    assert response.status_code == 201, response.text
    data = _list_ok(marketing_member_client, member_headers)
    assert data["activities"][0]["name"] == "x" * 115
    assert data["activities"][0]["event_title"] == "Short title"


def test_manage_name_over_100_is_not_silently_truncated(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Old code silently truncated event_title to 100 chars; now it is a 422."""
    response = _post(
        marketing_member_client,
        member_headers,
        {"activity_name": "y" * 110, "activity_type": "Blog post"},
    )
    assert response.status_code == 422


def test_annual_title_over_100_is_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Annual title is stored in event_title (100 chars): validate, never truncate."""
    response = _post(
        marketing_member_client,
        member_headers,
        {"title": "z" * 101, "date": "2023-09-15T00:00:00Z"},
    )
    assert response.status_code == 422


# --- 2. date_range strict parsing ---


@pytest.mark.parametrize("label", ["Feb 1 - 31", "Xyz 1 - 5", "foo - bar", "Dec 28 - 3"])
def test_create_invalid_date_range_is_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    label: str,
) -> None:
    """Invalid ranges are 422 at the edge (previously 500 or silently accepted)."""
    response = _post(
        marketing_member_client,
        member_headers,
        {"name": "Bad Range", "date_range": label},
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("label", ["Feb 1 - 31", "Xyz 1 - 5", "foo - bar", "Dec 28 - 3"])
def test_update_invalid_date_range_is_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    label: str,
) -> None:
    """PUT applies the same strict parser."""
    created = _post(
        marketing_member_client,
        member_headers,
        {"name": "Range Holder", "date_range": "Sep 1 - 30"},
    )
    assert created.status_code == 201
    response = marketing_member_client.put(
        f"{ACTIVITIES}/{created.json()['data']['id']}",
        headers=member_headers,
        json={"name": "Range Holder", "date_range": label},
    )
    assert response.status_code == 422


def test_january_range_created_in_december_lands_next_year(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Regression: 'Jan 3 - 5' entered on Dec 14 must be next January."""
    import app.utils.date_range as date_range_module

    monkeypatch.setattr(date_range_module, "_today", lambda: date(2026, 12, 14))
    response = _post(
        marketing_member_client,
        member_headers,
        {"name": "New Year Kickoff", "date_range": "Jan 3 - 5"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["data"]["end_date"] == "2027-01-05"


def test_cross_year_range_created(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Dec 28 - Jan 3 is a valid range ending in the following year."""
    import app.utils.date_range as date_range_module

    monkeypatch.setattr(date_range_module, "_today", lambda: date(2026, 12, 14))
    response = _post(
        marketing_member_client,
        member_headers,
        {"name": "Holiday Break", "date_range": "Dec 28 - Jan 3"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["data"]["end_date"] == "2027-01-03"


# --- 3. Contracts: CF-315 event popup, CF-313 PUT, CF-318 types/description ---

_EVENT_POPUP = {
    "event_title": "Spring Launch",
    "event_subtitle": "Q2 kickoff",
    "activity_type": "Blog",
}


def test_cf315_event_popup_contract_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-315 second contract (event_title, event_subtitle, activity_type) creates."""
    response = _post(marketing_member_client, member_headers, _EVENT_POPUP)
    assert response.status_code == 201, response.text
    data = response.json()["data"]
    assert data["event_title"] == "Spring Launch"
    assert data["event_subtitle"] == "Q2 kickoff"
    assert data["activity_type"] == "Blog"
    assert data["id"]


def test_cf315_event_popup_missing_subtitle_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """event_subtitle is required for the event popup contract."""
    body = {k: v for k, v in _EVENT_POPUP.items() if k != "event_subtitle"}
    response = _post(marketing_member_client, member_headers, body)
    assert response.status_code == 422


def test_cf315_event_popup_duplicate_title_409(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Duplicate event title returns 409."""
    assert _post(marketing_member_client, member_headers, _EVENT_POPUP).status_code == 201
    second = _post(
        marketing_member_client,
        member_headers,
        {**_EVENT_POPUP, "event_subtitle": "Other"},
    )
    assert second.status_code == 409


def test_cf315_event_popup_invalid_type_400(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-315 AC: activity_type not in the allowed list returns 400."""
    response = _post(
        marketing_member_client,
        member_headers,
        {**_EVENT_POPUP, "activity_type": "Nope"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_ACTIVITY_TYPE"


def test_cf313_put_annual_contract_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-313: PUT accepts title/description/date."""
    created = _post(
        marketing_member_client,
        member_headers,
        {"title": "Launch Day", "date": "2023-09-15T00:00:00Z", "description": "Main"},
    )
    assert created.status_code == 201
    activity_id = created.json()["data"]["id"]
    response = marketing_member_client.put(
        f"{ACTIVITIES}/{activity_id}",
        headers=member_headers,
        json={"title": "Launch Day v2", "description": "Moved", "date": "2023-09-20T00:00:00Z"},
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["title"] == "Launch Day v2"
    assert data["description"] == "Moved"
    assert data["date"].startswith("2023-09-20")
    assert data["end_date"] == "2023-09-20"


def test_cf313_put_annual_partial_title_only(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-313: all PUT fields are optional; only provided ones change."""
    created = _post(
        marketing_member_client,
        member_headers,
        {"title": "Partial", "date": "2023-10-01T00:00:00Z", "description": "Keep me"},
    )
    activity_id = created.json()["data"]["id"]
    response = marketing_member_client.put(
        f"{ACTIVITIES}/{activity_id}",
        headers=member_headers,
        json={"title": "Partial renamed"},
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["title"] == "Partial renamed"
    assert data["description"] == "Keep me"
    assert data["end_date"] == "2023-10-01"


def test_cf313_put_annual_invalid_date_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Invalid ISO date on PUT is a validation error."""
    created = _post(
        marketing_member_client,
        member_headers,
        {"title": "Bad Date", "date": "2023-10-01T00:00:00Z"},
    )
    response = marketing_member_client.put(
        f"{ACTIVITIES}/{created.json()['data']['id']}",
        headers=member_headers,
        json={"date": "not-a-date"},
    )
    assert response.status_code == 422


def test_cf318_manage_invalid_type_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """CF-318 lists 401/409/422 only: invalid activity_type is 422."""
    response = _post(
        marketing_member_client,
        member_headers,
        {"activity_name": "Bad Type", "activity_type": "Carrier pigeon"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_ACTIVITY_TYPE"


def test_cf318_manage_update_invalid_type_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Manage PUT with invalid type is 422."""
    created = _post(
        marketing_member_client,
        member_headers,
        {"activity_name": "Valid", "activity_type": "Email send"},
    )
    response = marketing_member_client.put(
        f"{ACTIVITIES}/{created.json()['data']['id']}",
        headers=member_headers,
        json={"activity_name": "Valid", "activity_type": "Carrier pigeon"},
    )
    assert response.status_code == 422


def test_manage_description_not_overwritten_with_empty(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Manage payload with `description` (no notes) keeps the description."""
    response = _post(
        marketing_member_client,
        member_headers,
        {"activity_name": "Desc Only", "activity_type": "Blog post", "description": "Keep"},
    )
    assert response.status_code == 201
    assert response.json()["data"]["description"] == "Keep"
    assert response.json()["data"]["notes"] == "Keep"


def test_activity_types_table_values_accepted(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    marketing_session: Session,
) -> None:
    """Types configured in activity_types are valid on every contract."""
    marketing_session.add(ActivityType(activity_name="Podcast", color="#123456", is_active=True))
    marketing_session.commit()
    manage = _post(
        marketing_member_client,
        member_headers,
        {"activity_name": "Ep 1", "activity_type": "Podcast"},
    )
    assert manage.status_code == 201, manage.text
    popup = _post(
        marketing_member_client,
        member_headers,
        {
            "activity_name": "Ep 2",
            "activity_type": "Podcast",
            "description": "d",
            "end_date": "2025-01-01",
        },
    )
    assert popup.status_code == 201, popup.text
    # Legacy built-in values stay valid for backward compatibility.
    legacy = _post(
        marketing_member_client,
        member_headers,
        {"activity_name": "Ep 3", "activity_type": "Email send"},
    )
    assert legacy.status_code == 201


@pytest.mark.parametrize(
    "body",
    [
        {"name": "Cal", "date_range": "Sep 1 - 30", "activity_type": "Nonsense"},
        {"title": "Annual", "date": "2023-09-15T00:00:00Z", "activity_type": "Nonsense"},
        {"title": "Camp", "campaign_code": "ZZ-1", "activity_type": "Nonsense"},
    ],
)
def test_activity_type_validated_on_every_contract(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    body: dict,
) -> None:
    """Calendar/annual/campaign paths no longer store arbitrary activity types."""
    response = _post(marketing_member_client, member_headers, body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_ACTIVITY_TYPE"


def test_calendar_accepts_builtin_type_from_manage_list(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Built-in types from either legacy list are accepted on any path."""
    response = _post(
        marketing_member_client,
        member_headers,
        {"name": "Cal Type", "date_range": "Sep 1 - 30", "activity_type": "SMS send"},
    )
    assert response.status_code == 201, response.text


# --- 4. Duplicate checks on both unique keys + campaign_code ---


def test_manage_duplicate_event_title_same_day_409(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """(event_title, end_date) is unique even when activity names differ."""
    first = _post(
        marketing_member_client,
        member_headers,
        {"activity_name": "Name A", "activity_type": "Blog post", "event_title": "Shared"},
    )
    assert first.status_code == 201, first.text
    second = _post(
        marketing_member_client,
        member_headers,
        {"activity_name": "Name B", "activity_type": "Blog post", "event_title": "Shared"},
    )
    assert second.status_code == 409


def test_calendar_conflicts_with_popup_on_event_title_and_end_date(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Calendar path checks the (event_title, end_date) key, not just the name."""
    popup = _post(
        marketing_member_client,
        member_headers,
        {
            "activity_name": "Popup",
            "activity_type": "Blog",
            "description": "d",
            "end_date": "2024-09-30",
            "event_title": "Rally",
        },
    )
    assert popup.status_code == 201
    calendar = _post(
        marketing_member_client,
        member_headers,
        {"name": "Calendar", "date_range": "Sep 1 - 30, 2024", "event_title": "Rally"},
    )
    assert calendar.status_code == 409


def test_popup_campaign_code_is_checked_and_stored(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """campaign_code supplied on any contract is unique (409) and persisted."""
    first = _post(
        marketing_member_client,
        member_headers,
        {"title": "Annual", "date": "2023-09-15T00:00:00Z", "campaign_code": "DUP-1"},
    )
    assert first.status_code == 201
    second = _post(
        marketing_member_client,
        member_headers,
        {
            "activity_name": "Popup",
            "activity_type": "Blog",
            "description": "d",
            "end_date": "2024-01-01",
            "campaign_code": "DUP-1",
        },
    )
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "ACTIVITY_CAMPAIGN_CODE_EXISTS"


def test_update_into_existing_event_title_and_date_409(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Calendar PUT that collides on (event_title, end_date) is 409, not a DB error."""
    a = _post(
        marketing_member_client,
        member_headers,
        {"name": "Alpha", "date_range": "Sep 1 - 30, 2024"},
    )
    b = _post(
        marketing_member_client,
        member_headers,
        {"name": "Beta", "date_range": "Sep 1 - 29, 2024", "event_title": "Alpha"},
    )
    assert a.status_code == 201 and b.status_code == 201, (a.text, b.text)
    response = marketing_member_client.put(
        f"{ACTIVITIES}/{b.json()['data']['id']}",
        headers=member_headers,
        json={"name": "Beta", "date_range": "Sep 1 - 30, 2024", "event_title": "Alpha"},
    )
    assert response.status_code == 409


def test_soft_deleted_rows_do_not_block_recreate(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Uniqueness only applies to active rows."""
    body = {"activity_name": "Recycle", "activity_type": "Blog post"}
    created = _post(marketing_member_client, member_headers, body)
    marketing_member_client.delete(
        f"{ACTIVITIES}/{created.json()['data']['id']}", headers=member_headers
    )
    assert _post(marketing_member_client, member_headers, body).status_code == 201


# --- 5. Campaign code generator ---


def test_generated_campaign_code_matches_documented_format(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """C{month}-M{monday-week}-Y{yy}: 2023-09-15 is in the 3rd Monday-based week."""
    response = _post(
        marketing_member_client,
        member_headers,
        {"title": "Code Check", "date": "2023-09-15T00:00:00Z"},
    )
    assert response.status_code == 201
    assert response.json()["data"]["campaign_code"] == "C9-M3-Y23"


def test_generated_campaign_code_retries_on_collision(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
    """Two activities in the same week get distinct generated codes."""
    first = _post(
        marketing_member_client,
        member_headers,
        {"title": "One", "date": "2023-09-15T00:00:00Z"},
    )
    second = _post(
        marketing_member_client,
        member_headers,
        {"title": "Two", "date": "2023-09-15T00:00:00Z"},
    )
    assert first.status_code == 201 and second.status_code == 201
    codes = {first.json()["data"]["campaign_code"], second.json()["data"]["campaign_code"]}
    assert len(codes) == 2
