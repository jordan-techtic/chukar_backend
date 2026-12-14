"""Contract: soft-deleted rows never block re-creating the same name/code.

Services treat ``is_active = false`` rows as gone and only check uniqueness among
active rows; the database must agree (partial unique indexes ``WHERE is_active``).
These tests run on SQLite with the SAME partial indexes as PostgreSQL (declared in
the models' ``__table_args__``), so a full-table unique index sneaking back in fails
here instead of returning 500 in production.
"""

import uuid
from collections.abc import Callable
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.activity_type import ActivityType
from app.models.category import Category
from app.models.holiday import Holiday
from app.models.marketing_calendar_filter import MarketingCalendarFilter

BASE = "/api/v1/marketing-team-member"


def _soft_delete(session: Session, model: type, row_id: str) -> None:
    session.execute(update(model).where(model.id == uuid.UUID(row_id)).values(is_active=False))
    session.commit()


def _create(client: TestClient, headers: dict[str, str], path: str, body: dict) -> str:
    response = client.post(f"{BASE}{path}", headers=headers, json=body)
    assert response.status_code == 201, response.text
    return response.json()["data"]["id"]


def _assert_duplicate_rejected(
    client: TestClient, headers: dict[str, str], path: str, body: dict
) -> None:
    response = client.post(f"{BASE}{path}", headers=headers, json=body)
    assert response.status_code == 409, response.text


# ---------------------------------------------------------------- via DELETE API


def test_category_delete_then_recreate_same_name(
    marketing_member_client: TestClient, member_headers: dict[str, str]
) -> None:
    body = {"category_name": "Recreated Category", "description": "x"}
    first_id = _create(marketing_member_client, member_headers, "/categories", body)
    _assert_duplicate_rejected(marketing_member_client, member_headers, "/categories", body)
    deleted = marketing_member_client.delete(
        f"{BASE}/categories/{first_id}", headers=member_headers
    )
    assert deleted.status_code == 204, deleted.text
    second_id = _create(marketing_member_client, member_headers, "/categories", body)
    assert second_id != first_id


def test_activity_delete_then_recreate_same_name(
    marketing_member_client: TestClient, member_headers: dict[str, str]
) -> None:
    body = {
        "activity_name": "Recreated Activity",
        "activity_type": "Offers and Campaigns",
        "description": "Describe key objectives, milestones and channels...",
        "end_date": "2026-12-31",
        "full_name": "Jane Doe",
    }
    first_id = _create(marketing_member_client, member_headers, "/activities", body)
    _assert_duplicate_rejected(marketing_member_client, member_headers, "/activities", body)
    deleted = marketing_member_client.delete(
        f"{BASE}/activities/{first_id}", headers=member_headers
    )
    assert deleted.status_code == 204, deleted.text
    second_id = _create(marketing_member_client, member_headers, "/activities", body)
    assert second_id != first_id


# --------------------------------------- soft-deleted out of band (no DELETE route)


@pytest.mark.parametrize(
    ("path", "model", "body"),
    [
        (
            "/holidays",
            Holiday,
            {"holiday_name": "Recreated Day", "start_date": "2026-11-25", "end_date": "2026-11-25"},
        ),
        (
            "/activity-types",
            ActivityType,
            {
                "activity_name": "Recreated Type",
                "description": "d",
                "email_subject_or_audience_notes": "n",
                "color": "#FF5733",
                "category": "Email",
            },
        ),
    ],
)
def test_soft_deleted_name_can_be_recreated(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    marketing_session: Session,
    path: str,
    model: type,
    body: dict,
) -> None:
    first_id = _create(marketing_member_client, member_headers, path, body)
    _assert_duplicate_rejected(marketing_member_client, member_headers, path, body)
    _soft_delete(marketing_session, model, first_id)
    second_id = _create(marketing_member_client, member_headers, path, body)
    assert second_id != first_id


def test_soft_deleted_filter_preset_can_be_saved_again(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    marketing_session: Session,
) -> None:
    category = Category(category_name="Filter Cat", description="x", is_active=True)
    activity_type = ActivityType(
        activity_name="Filter Type", color="#FF5733", category="Filter Cat", is_active=True
    )
    marketing_session.add_all([category, activity_type])
    marketing_session.commit()
    body = {
        "activity_categories": [str(category.id)],
        "activity_types": [str(activity_type.id)],
        "email": "user@example.com",
    }
    first = marketing_member_client.post(f"{BASE}/filters", headers=member_headers, json=body)
    assert first.status_code == 201, first.text
    marketing_session.execute(update(MarketingCalendarFilter).values(is_active=False))
    marketing_session.commit()
    again = marketing_member_client.post(f"{BASE}/filters", headers=member_headers, json=body)
    assert again.status_code == 201, again.text


# ------------------------------------------------ DB level: same rules as Postgres


def _category(**kw: object) -> Category:
    return Category(category_name="Dup", **kw)


def _holiday(**kw: object) -> Holiday:
    return Holiday(holiday_name="Dup", start_date=date(2026, 1, 1), end_date=date(2026, 1, 1), **kw)


def _activity_type(**kw: object) -> ActivityType:
    return ActivityType(activity_name="Dup", color="#000000", **kw)


def _activity_by_name(**kw: object) -> Activity:
    return Activity(
        activity_name="Dup",
        event_title=f"t-{uuid.uuid4().hex[:8]}",
        activity_type="Event",
        description="d",
        end_date=date(2026, 1, 1),
        **kw,
    )


def _activity_by_title(**kw: object) -> Activity:
    return Activity(
        activity_name=f"n-{uuid.uuid4().hex[:8]}",
        event_title="Dup",
        activity_type="Event",
        description="d",
        end_date=date(2026, 1, 1),
        **kw,
    )


def _activity_by_code(**kw: object) -> Activity:
    return Activity(
        activity_name=f"n-{uuid.uuid4().hex[:8]}",
        event_title=f"t-{uuid.uuid4().hex[:8]}",
        activity_type="Event",
        description="d",
        end_date=date(2026, 1, 1),
        campaign_code="C1-M1-Y26",
        **kw,
    )


@pytest.mark.parametrize(
    "factory",
    [
        _category,
        _holiday,
        _activity_type,
        _activity_by_name,
        _activity_by_title,
        _activity_by_code,
    ],
)
def test_db_unique_only_among_active_rows(
    marketing_session: Session, factory: Callable[..., object]
) -> None:
    marketing_session.add(factory(is_active=False))
    marketing_session.add(factory(is_active=False))
    marketing_session.commit()  # any number of inactive duplicates is fine

    marketing_session.add(factory(is_active=True))
    marketing_session.commit()  # one active alongside inactive ones is fine

    marketing_session.add(factory(is_active=True))
    with pytest.raises(IntegrityError):
        marketing_session.commit()  # two ACTIVE duplicates are rejected
    marketing_session.rollback()


def test_db_null_campaign_codes_never_conflict(marketing_session: Session) -> None:
    for _ in range(2):
        activity = _activity_by_code(is_active=True)
        activity.campaign_code = None
        marketing_session.add(activity)
    marketing_session.commit()


def test_db_filter_fingerprint_unique_only_among_active(
    marketing_session: Session, regular_user
) -> None:
    def preset(active: bool) -> MarketingCalendarFilter:
        return MarketingCalendarFilter(
            user_id=regular_user.id,
            fingerprint="f" * 64,
            category_ids="[]",
            type_ids="[]",
            email="user@example.com",
            is_active=active,
        )

    marketing_session.add_all([preset(False), preset(False), preset(True)])
    marketing_session.commit()
    marketing_session.add(preset(True))
    with pytest.raises(IntegrityError):
        marketing_session.commit()
    marketing_session.rollback()
