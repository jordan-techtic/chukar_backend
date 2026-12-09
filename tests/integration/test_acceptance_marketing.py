"""Acceptance tests for marketing module tickets CF-316, CF-320, CF-324, CF-315, CF-308, CF-311."""

import uuid
from io import BytesIO

import pytest
from fastapi.testclient import TestClient

POPUP_ACTIVITY = {
    "activity_name": "Summer Campaign",
    "event_title": "Summer Campaign",
    "event_subtitle": "Wave 1",
    "activity_type": "Blog",
    "description": "Drive awareness across blog and email.",
    "end_date": "2026-08-15",
    "full_name": "Jane Doe",
}

MONTHLY_ACTIVITY = {
    "name": "Great Prosser Balloon Rally",
    "date_range": "Sep 1 - 30",
    "description": "A fun balloon rally event.",
}


# --- CF-316 Profile ---


def test_cf316_profile_update_success(acceptance_client: TestClient) -> None:
    response = acceptance_client.put(
        "/api/v1/marketing-team-member/profile",
        headers=acceptance_client.admin_headers,
        json={
            "first_name": "Amy",
            "last_name": "Morse",
            "email": "admin@test.com",
            "phone_number": "+01 54545 45454",
            "bio": "Tell us about yourself...",
        },
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["first_name"] == "Amy"
    assert data["email"] == "admin@test.com"


def test_cf316_profile_validation_422(acceptance_client: TestClient) -> None:
    response = acceptance_client.put(
        "/api/v1/marketing-team-member/profile",
        headers=acceptance_client.admin_headers,
        json={"first_name": "", "last_name": "X", "email": "bad"},
    )
    assert response.status_code == 422
    assert "detail" in response.json()


def test_cf316_profile_duplicate_email_409(acceptance_client: TestClient) -> None:
    response = acceptance_client.put(
        "/api/v1/marketing-team-member/profile",
        headers=acceptance_client.admin_headers,
        json={
            "first_name": "Amy",
            "last_name": "Morse",
            "email": "taken@calendarflow.io",
        },
    )
    assert response.status_code == 409
    assert "detail" in response.json()


def test_cf316_password_change_success(acceptance_client: TestClient) -> None:
    response = acceptance_client.patch(
        "/api/v1/marketing-team-member/profile/password",
        headers=acceptance_client.member_headers,
        json={
            "current_password": "TestUser123!",
            "new_password": "NewPass1!word",
            "confirm_password": "NewPass1!word",
        },
    )
    assert response.status_code == 200


def test_cf316_password_mismatch_400(acceptance_client: TestClient) -> None:
    response = acceptance_client.patch(
        "/api/v1/marketing-team-member/profile/password",
        headers=acceptance_client.member_headers,
        json={
            "current_password": "TestUser123!",
            "new_password": "NewPass1!word",
            "confirm_password": "Different1!",
        },
    )
    assert response.status_code == 400
    assert "detail" in response.json()


def test_cf316_profile_unauthenticated_401(acceptance_client: TestClient) -> None:
    response = acceptance_client.put(
        "/api/v1/marketing-team-member/profile",
        json={"first_name": "A", "last_name": "B", "email": "x@y.com"},
    )
    assert response.status_code == 401


def test_cf316_inactive_user_401(acceptance_client: TestClient) -> None:
    response = acceptance_client.put(
        "/api/v1/marketing-team-member/profile",
        headers=acceptance_client.inactive_headers,
        json={"first_name": "A", "last_name": "B", "email": "inactive@test.com"},
    )
    assert response.status_code == 401


# --- CF-324 Holidays ---


def _create_holiday(client: TestClient, name: str) -> None:
    client.post(
        "/api/v1/marketing-team-member/holidays",
        headers=client.admin_headers,
        json={
            "holiday_name": name,
            "start_date": "2026-11-25",
            "end_date": "2026-11-25",
        },
    )


def test_cf324_create_holiday_201(acceptance_client: TestClient) -> None:
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/holidays",
        headers=acceptance_client.admin_headers,
        json={
            "holiday_name": "Thanksgiving Day",
            "start_date": "2026-11-25",
            "end_date": "2026-11-25",
        },
    )
    assert response.status_code == 201
    assert "id" in response.json()["data"]


def test_cf324_holiday_validation_422(acceptance_client: TestClient) -> None:
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/holidays",
        headers=acceptance_client.admin_headers,
        json={"holiday_name": "", "start_date": "2026-11-25", "end_date": "2026-11-25"},
    )
    assert response.status_code == 422


def test_cf324_holiday_duplicate_409(acceptance_client: TestClient) -> None:
    payload = {
        "holiday_name": "Unique Holiday",
        "start_date": "2026-12-25",
        "end_date": "2026-12-25",
    }
    assert acceptance_client.post(
        "/api/v1/marketing-team-member/holidays",
        headers=acceptance_client.admin_headers,
        json=payload,
    ).status_code == 201
    dup = acceptance_client.post(
        "/api/v1/marketing-team-member/holidays",
        headers=acceptance_client.admin_headers,
        json=payload,
    )
    assert dup.status_code == 409


def test_cf324_list_holidays_pagination(acceptance_client: TestClient) -> None:
    for idx in range(25):
        _create_holiday(acceptance_client, f"Holiday {idx:02d}")
    page1 = acceptance_client.get(
        "/api/v1/marketing-team-member/holidays?page=1&limit=20",
        headers=acceptance_client.admin_headers,
    )
    assert page1.status_code == 200
    data = page1.json()["data"]
    assert len(data["items"]) == 20
    assert data["total"] >= 25
    assert data["has_next"] is True
    page2 = acceptance_client.get(
        "/api/v1/marketing-team-member/holidays?page=2&limit=20",
        headers=acceptance_client.admin_headers,
    )
    assert page2.status_code == 200
    assert len(page2.json()["data"]["items"]) >= 5


def test_cf324_pagination_invalid_limit_422(acceptance_client: TestClient) -> None:
    response = acceptance_client.get(
        "/api/v1/marketing-team-member/holidays?limit=0",
        headers=acceptance_client.admin_headers,
    )
    assert response.status_code == 422


def test_cf324_pagination_limit_over_max_422(acceptance_client: TestClient) -> None:
    response = acceptance_client.get(
        "/api/v1/marketing-team-member/holidays?limit=101",
        headers=acceptance_client.admin_headers,
    )
    assert response.status_code == 422


def test_cf324_holiday_not_found_404(acceptance_client: TestClient) -> None:
    response = acceptance_client.get(
        f"/api/v1/marketing-team-member/holidays/{uuid.uuid4()}",
        headers=acceptance_client.admin_headers,
    )
    assert response.status_code == 404


def test_cf324_holidays_unauthenticated_401(acceptance_client: TestClient) -> None:
    assert acceptance_client.get("/api/v1/marketing-team-member/holidays").status_code == 401


def test_cf324_holidays_forbidden_403(acceptance_client: TestClient) -> None:
    response = acceptance_client.get(
        "/api/v1/marketing-team-member/holidays",
        headers=acceptance_client.viewer_headers,
    )
    assert response.status_code == 403


# --- CF-320 Categories ---


def test_cf320_create_category_201(acceptance_client: TestClient) -> None:
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/categories",
        headers=acceptance_client.admin_headers,
        json={"category_name": "New Category", "description": "Desc"},
    )
    assert response.status_code == 201
    assert response.json()["data"]["category_name"] == "New Category"


def test_cf320_category_validation_422(acceptance_client: TestClient) -> None:
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/categories",
        headers=acceptance_client.admin_headers,
        json={"category_name": ""},
    )
    assert response.status_code == 422


def test_cf320_category_duplicate_409(acceptance_client: TestClient) -> None:
    payload = {"category_name": "Duplicate Cat"}
    assert acceptance_client.post(
        "/api/v1/marketing-team-member/categories",
        headers=acceptance_client.admin_headers,
        json=payload,
    ).status_code == 201
    assert acceptance_client.post(
        "/api/v1/marketing-team-member/categories",
        headers=acceptance_client.admin_headers,
        json=payload,
    ).status_code == 409


def test_cf320_category_unauthenticated_401(acceptance_client: TestClient) -> None:
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/categories",
        json={"category_name": "X"},
    )
    assert response.status_code == 401


def test_cf320_category_forbidden_403(acceptance_client: TestClient) -> None:
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/categories",
        headers=acceptance_client.viewer_headers,
        json={"category_name": "X"},
    )
    assert response.status_code == 403


# --- CF-315 Popup activities ---


def test_cf315_create_popup_activity_201(acceptance_client: TestClient) -> None:
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=acceptance_client.admin_headers,
        json=POPUP_ACTIVITY,
    )
    assert response.status_code == 201
    body = response.json()["data"]
    assert body["activity_name"] == "Summer Campaign"
    assert body["activity_type"] == "Blog"


def test_cf315_empty_event_title_422(acceptance_client: TestClient) -> None:
    payload = {**POPUP_ACTIVITY, "event_title": ""}
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=acceptance_client.admin_headers,
        json=payload,
    )
    assert response.status_code == 422


def test_cf315_activity_name_too_long_422(acceptance_client: TestClient) -> None:
    payload = {**POPUP_ACTIVITY, "activity_name": "x" * 101}
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=acceptance_client.admin_headers,
        json=payload,
    )
    assert response.status_code == 422


def test_cf315_invalid_activity_type_400(acceptance_client: TestClient) -> None:
    payload = {**POPUP_ACTIVITY, "activity_type": "Not Valid"}
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=acceptance_client.admin_headers,
        json=payload,
    )
    assert response.status_code == 400


def test_cf315_invalid_end_date_400(acceptance_client: TestClient) -> None:
    payload = {**POPUP_ACTIVITY, "end_date": "not-a-date"}
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=acceptance_client.admin_headers,
        json=payload,
    )
    assert response.status_code == 400


def test_cf315_empty_description_422(acceptance_client: TestClient) -> None:
    payload = {**POPUP_ACTIVITY, "description": ""}
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=acceptance_client.admin_headers,
        json=payload,
    )
    assert response.status_code == 422


def test_cf315_duplicate_event_title_409(acceptance_client: TestClient) -> None:
    assert acceptance_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=acceptance_client.admin_headers,
        json=POPUP_ACTIVITY,
    ).status_code == 201
    dup = acceptance_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=acceptance_client.admin_headers,
        json={**POPUP_ACTIVITY, "activity_name": "Other", "end_date": "2026-09-01"},
    )
    assert dup.status_code == 409


def test_cf315_duplicate_name_same_end_date_409(acceptance_client: TestClient) -> None:
    assert acceptance_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=acceptance_client.admin_headers,
        json=POPUP_ACTIVITY,
    ).status_code == 201
    dup = acceptance_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=acceptance_client.admin_headers,
        json={**POPUP_ACTIVITY, "event_title": "Different Title", "event_subtitle": "Sub2"},
    )
    assert dup.status_code == 409


def test_cf315_activity_unauthenticated_401(acceptance_client: TestClient) -> None:
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/activities",
        json=POPUP_ACTIVITY,
    )
    assert response.status_code == 401


def test_cf315_activity_forbidden_403(acceptance_client: TestClient) -> None:
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=acceptance_client.viewer_headers,
        json=POPUP_ACTIVITY,
    )
    assert response.status_code == 403


def test_cf315_expired_token_401(acceptance_client: TestClient) -> None:
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=acceptance_client.expired_headers,
        json=POPUP_ACTIVITY,
    )
    assert response.status_code == 401


# --- CF-311 Monthly activities ---


def test_cf311_create_monthly_activity_201(acceptance_client: TestClient) -> None:
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=acceptance_client.admin_headers,
        json=MONTHLY_ACTIVITY,
    )
    assert response.status_code == 201
    assert response.json()["data"]["name"] == MONTHLY_ACTIVITY["name"]


def test_cf311_monthly_validation_422(acceptance_client: TestClient) -> None:
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=acceptance_client.admin_headers,
        json={"name": "Only name"},
    )
    assert response.status_code == 422


def test_cf311_monthly_duplicate_409(acceptance_client: TestClient) -> None:
    assert acceptance_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=acceptance_client.admin_headers,
        json=MONTHLY_ACTIVITY,
    ).status_code == 201
    assert acceptance_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=acceptance_client.admin_headers,
        json=MONTHLY_ACTIVITY,
    ).status_code == 409


def test_cf311_list_activities_pagination(acceptance_client: TestClient) -> None:
    for idx in range(22):
        acceptance_client.post(
            "/api/v1/marketing-team-member/activities",
            headers=acceptance_client.admin_headers,
            json={"name": f"Act {idx:02d}", "date_range": "Sep 1 - 2"},
        )
    response = acceptance_client.get(
        "/api/v1/marketing-team-member/activities?page=1&limit=20&sort=name",
        headers=acceptance_client.admin_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert len(data["items"]) == 20
    assert data["total"] >= 22


def test_cf311_update_activity_200(acceptance_client: TestClient) -> None:
    created = acceptance_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=acceptance_client.admin_headers,
        json={"name": "Budget Reallocation", "date_range": "Sep 1 - 13"},
    )
    activity_id = created.json()["data"]["id"]
    response = acceptance_client.put(
        f"/api/v1/marketing-team-member/activities/{activity_id}",
        headers=acceptance_client.admin_headers,
        json={
            "name": "Budget Reallocation",
            "date_range": "Sep 1 - 30",
            "description": "Updated",
        },
    )
    assert response.status_code == 200


def test_cf311_delete_activity_204(acceptance_client: TestClient) -> None:
    created = acceptance_client.post(
        "/api/v1/marketing-team-member/activities",
        headers=acceptance_client.admin_headers,
        json={"name": "Temp", "date_range": "Oct 1 - 5"},
    )
    activity_id = created.json()["data"]["id"]
    response = acceptance_client.delete(
        f"/api/v1/marketing-team-member/activities/{activity_id}",
        headers=acceptance_client.admin_headers,
    )
    assert response.status_code == 204


def test_cf311_update_missing_404(acceptance_client: TestClient) -> None:
    response = acceptance_client.put(
        f"/api/v1/marketing-team-member/activities/{uuid.uuid4()}",
        headers=acceptance_client.admin_headers,
        json={"name": "X", "date_range": "Sep 1 - 2"},
    )
    assert response.status_code == 404


def test_cf311_list_unauthenticated_401(acceptance_client: TestClient) -> None:
    assert acceptance_client.get("/api/v1/marketing-team-member/activities").status_code == 401


# --- CF-308 Calendar / events ---

_EVENT = {
    "title": "Great Prosser Balloon Rally",
    "start_date": "2023-09-01T00:00:00Z",
    "end_date": "2023-09-01T23:59:59Z",
    "description": "Annual festival",
}


def test_cf308_list_calendar_200(acceptance_client: TestClient) -> None:
    response = acceptance_client.get(
        "/api/v1/marketing-team-member/calendar?page=1&limit=10",
        headers=acceptance_client.admin_headers,
    )
    assert response.status_code == 200
    assert "total_count" in response.json()["data"]


def test_cf308_create_note_201(acceptance_client: TestClient) -> None:
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/calendar/notes",
        headers=acceptance_client.admin_headers,
        json={"title": "Kickoff", "content": "Prepare slides"},
    )
    assert response.status_code == 201
    assert response.json()["data"]["title"] == "Kickoff"


def test_cf308_note_validation_422(acceptance_client: TestClient) -> None:
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/calendar/notes",
        headers=acceptance_client.admin_headers,
        json={"title": "", "content": ""},
    )
    assert response.status_code == 422


def test_cf308_duplicate_note_409(acceptance_client: TestClient) -> None:
    payload = {"title": "Same Title", "content": "A"}
    assert acceptance_client.post(
        "/api/v1/marketing-team-member/calendar/notes",
        headers=acceptance_client.admin_headers,
        json=payload,
    ).status_code == 201
    assert acceptance_client.post(
        "/api/v1/marketing-team-member/calendar/notes",
        headers=acceptance_client.admin_headers,
        json={**payload, "content": "B"},
    ).status_code == 409


def test_cf308_update_note_200(acceptance_client: TestClient) -> None:
    created = acceptance_client.post(
        "/api/v1/marketing-team-member/calendar/notes",
        headers=acceptance_client.admin_headers,
        json={"title": "Note A", "content": "Body"},
    )
    note_id = created.json()["data"]["id"]
    response = acceptance_client.put(
        f"/api/v1/marketing-team-member/calendar/notes/{note_id}",
        headers=acceptance_client.admin_headers,
        json={"title": "Note A", "content": "Updated body"},
    )
    assert response.status_code == 200


def test_cf308_delete_note_204(acceptance_client: TestClient) -> None:
    created = acceptance_client.post(
        "/api/v1/marketing-team-member/calendar/notes",
        headers=acceptance_client.admin_headers,
        json={"title": "Delete me", "content": "Body"},
    )
    note_id = created.json()["data"]["id"]
    assert acceptance_client.delete(
        f"/api/v1/marketing-team-member/calendar/notes/{note_id}",
        headers=acceptance_client.admin_headers,
    ).status_code == 204


def test_cf308_note_not_found_404(acceptance_client: TestClient) -> None:
    response = acceptance_client.put(
        f"/api/v1/marketing-team-member/calendar/notes/{uuid.uuid4()}",
        headers=acceptance_client.admin_headers,
        json={"title": "X", "content": "Y"},
    )
    assert response.status_code == 404


def test_cf308_calendar_unauthenticated_401(acceptance_client: TestClient) -> None:
    assert acceptance_client.get("/api/v1/marketing-team-member/calendar").status_code == 401


def test_cf308_list_events_200(acceptance_client: TestClient) -> None:
    acceptance_client.post(
        "/api/v1/marketing-team-member/events",
        headers=acceptance_client.admin_headers,
        json=_EVENT,
    )
    response = acceptance_client.get(
        "/api/v1/marketing-team-member/events?page=1&limit=10",
        headers=acceptance_client.admin_headers,
    )
    assert response.status_code == 200


def test_cf308_create_event_201(acceptance_client: TestClient) -> None:
    response = acceptance_client.post(
        "/api/v1/marketing-team-member/events",
        headers=acceptance_client.admin_headers,
        json={**_EVENT, "title": "Unique Event"},
    )
    assert response.status_code == 201


def test_cf308_update_event_200(acceptance_client: TestClient) -> None:
    created = acceptance_client.post(
        "/api/v1/marketing-team-member/events",
        headers=acceptance_client.admin_headers,
        json={**_EVENT, "title": "Updatable"},
    )
    event_id = created.json()["data"]["id"]
    response = acceptance_client.put(
        f"/api/v1/marketing-team-member/events/{event_id}",
        headers=acceptance_client.admin_headers,
        json={"title": "Updated Title"},
    )
    assert response.status_code == 200


def test_cf308_delete_event_204(acceptance_client: TestClient) -> None:
    created = acceptance_client.post(
        "/api/v1/marketing-team-member/events",
        headers=acceptance_client.admin_headers,
        json={**_EVENT, "title": "Deletable"},
    )
    event_id = created.json()["data"]["id"]
    assert acceptance_client.delete(
        f"/api/v1/marketing-team-member/events/{event_id}",
        headers=acceptance_client.admin_headers,
    ).status_code == 204


def test_cf308_events_unauthenticated_401(acceptance_client: TestClient) -> None:
    assert acceptance_client.post(
        "/api/v1/marketing-team-member/events",
        json=_EVENT,
    ).status_code == 401
