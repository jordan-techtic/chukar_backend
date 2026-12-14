"""Runnable acceptance tests mapping CF-319 through CF-322 (one test minimum per criterion)."""

import uuid

from fastapi.testclient import TestClient

from app.core.security import create_access_token

ACTIVITY_TYPES = "/api/v1/marketing-team-member/activity-types"
NOTES = "/api/v1/marketing-team-member/notes"
SOCIAL = "/api/v1/marketing-team-member/social-posts"
ACTIVITIES = "/api/v1/marketing-team-member/activities"
EVENTS = "/api/v1/marketing-team-member/events"
HOLIDAYS = "/api/v1/marketing-team-member/holidays"
CATEGORIES = "/api/v1/marketing-team-member/categories"
USERS = "/api/v1/marketing-team-member/users"
INVITE = "/api/v1/marketing-team-member/invite"
FILTERS = "/api/v1/marketing-team-member/filters"
EMAIL_PERF = "/api/v1/marketing-team-member/email-performance"
AUDIENCE = "/api/v1/marketing-team-member/audience-breakdown"

_ACT_TYPE_BODY = {
    "activity_name": "Email Campaign",
    "description": "Monthly newsletter.",
    "email_subject_or_audience_notes": "Audience: Subscribers",
    "color": "#FF5733",
    "category": "Email",
    "unrecognized_hex_input": "ignored",
}

_MANAGE_ACTIVITY = {
    "activity_name": "Manage Act",
    "activity_type": "Blog post",
    "notes": "Notes here",
}

_EVENT_BODY = {
    "title": "Great Prosser Balloon Rally",
    "start_date": "2023-09-01T00:00:00Z",
    "end_date": "2023-09-01T23:59:59Z",
    "description": "Festival",
    "cost": "99.50",
}

_SOCIAL_BODY = {
    "title": "Great Prosser Balloon Rally",
    "content": "Join us!",
    "event_date": "2023-09-01T00:00:00Z",
    "image_url": "https://example.com/image.jpg",
}


def _detail(body: dict) -> None:
    """Assert standard error envelope includes detail."""
    assert "detail" in body


# --- CF-319 Activity Types ---


def test_cf319_create_activity_type_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  r = marketing_member_client.post(ACTIVITY_TYPES, headers=member_headers, json=_ACT_TYPE_BODY)
  assert r.status_code == 201
  data = r.json()["data"]
  assert data["activity_name"] == "Email Campaign"
  assert data["color"] == "#FF5733"
  assert data["id"]


def test_cf319_empty_activity_name_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  r = marketing_member_client.post(
      ACTIVITY_TYPES, headers=member_headers, json={**_ACT_TYPE_BODY, "activity_name": ""}
  )
  assert r.status_code == 422
  _detail(r.json())


def test_cf319_email_notes_too_long_400(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  r = marketing_member_client.post(
      ACTIVITY_TYPES,
      headers=member_headers,
      json={**_ACT_TYPE_BODY, "email_subject_or_audience_notes": "x" * 256},
  )
  assert r.status_code == 400
  assert r.json()["error"]["code"] == "FIELD_TOO_LONG"


def test_cf319_duplicate_name_409(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  assert marketing_member_client.post(ACTIVITY_TYPES, headers=member_headers, json=_ACT_TYPE_BODY).status_code == 201
  r = marketing_member_client.post(ACTIVITY_TYPES, headers=member_headers, json=_ACT_TYPE_BODY)
  assert r.status_code == 409
  assert r.json()["error"]["code"] == "ACTIVITY_TYPE_NAME_EXISTS"


def test_cf319_invalid_color_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  r = marketing_member_client.post(
      ACTIVITY_TYPES, headers=member_headers, json={**_ACT_TYPE_BODY, "color": "bad"}
  )
  assert r.status_code == 422
  _detail(r.json())


def test_cf319_unauthenticated_401(marketing_member_client: TestClient) -> None:
  assert marketing_member_client.post(ACTIVITY_TYPES, json=_ACT_TYPE_BODY).status_code == 401


def test_cf319_wrong_role_403(
    marketing_member_client: TestClient,
    other_user,
) -> None:
  headers = {"Authorization": f"Bearer {create_access_token(str(other_user.id))}"}
  assert marketing_member_client.post(ACTIVITY_TYPES, headers=headers, json=_ACT_TYPE_BODY).status_code == 403


# --- CF-310 Notes ---


def test_cf310_post_note_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  r = marketing_member_client.post(
      NOTES, headers=member_headers, json={"title": "T", "description": "D"}
  )
  assert r.status_code == 201
  assert r.json()["data"]["title"] == "T"


def test_cf310_missing_title_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  r = marketing_member_client.post(NOTES, headers=member_headers, json={"description": "only"})
  assert r.status_code == 422
  _detail(r.json())


def test_cf310_put_unknown_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  r = marketing_member_client.put(
      f"{NOTES}/{uuid.uuid4()}", headers=member_headers, json={"title": "X"}
  )
  assert r.status_code == 404
  _detail(r.json())


def test_cf310_get_notes_pagination_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  for i in range(3):
    marketing_member_client.post(
        NOTES,
        headers=member_headers,
        json={"title": f"Note {i}", "description": "body"},
    )
  r = marketing_member_client.get(NOTES, headers=member_headers, params={"limit": 2, "page": 2})
  assert r.status_code == 200
  data = r.json()["data"]
  assert data["limit"] == 2
  assert data["page"] == 2
  assert data["total_count"] == 3
  assert len(data["notes"]) == 1


def test_cf310_delete_note_204(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  nid = marketing_member_client.post(
      NOTES, headers=member_headers, json={"title": "Del", "description": "d"}
  ).json()["data"]["id"]
  assert marketing_member_client.delete(f"{NOTES}/{nid}", headers=member_headers).status_code == 204


def test_cf310_notes_401(marketing_member_client: TestClient) -> None:
  assert marketing_member_client.get(NOTES).status_code == 401


# --- CF-314 Social Posts ---


def test_cf314_social_crud_and_errors(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  created = marketing_member_client.post(SOCIAL, headers=member_headers, json=_SOCIAL_BODY)
  assert created.status_code == 201
  pid = created.json()["data"]["id"]
  assert marketing_member_client.get(f"{SOCIAL}/{pid}", headers=member_headers).status_code == 200
  assert (
      marketing_member_client.put(
          f"{SOCIAL}/{pid}",
          headers=member_headers,
          json={**_SOCIAL_BODY, "title": "Updated"},
      ).status_code
      == 200
  )
  assert marketing_member_client.delete(f"{SOCIAL}/{pid}", headers=member_headers).status_code == 204


def test_cf314_social_422_invalid(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  r = marketing_member_client.post(SOCIAL, headers=member_headers, json={"title": ""})
  assert r.status_code == 422
  _detail(r.json())


def test_cf314_social_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  assert (
      marketing_member_client.get(f"{SOCIAL}/{uuid.uuid4()}", headers=member_headers).status_code
      == 404
  )


def test_cf314_social_401(marketing_member_client: TestClient) -> None:
  assert marketing_member_client.post(SOCIAL, json=_SOCIAL_BODY).status_code == 401


# --- CF-313 Events, Activities, Metrics ---


def test_cf313_event_create_list_201_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  assert marketing_member_client.post(EVENTS, headers=member_headers, json=_EVENT_BODY).status_code == 201
  lst = marketing_member_client.get(EVENTS, headers=member_headers)
  assert lst.status_code == 200
  assert lst.json()["data"]["total_count"] >= 1


def test_cf313_event_duplicate_title_same_day_409(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  assert marketing_member_client.post(EVENTS, headers=member_headers, json=_EVENT_BODY).status_code == 201
  r = marketing_member_client.post(EVENTS, headers=member_headers, json=_EVENT_BODY)
  assert r.status_code == 409


def test_cf313_event_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  assert marketing_member_client.get(f"{EVENTS}/{uuid.uuid4()}", headers=member_headers).status_code == 404


def test_cf313_event_put_delete(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  eid = marketing_member_client.post(EVENTS, headers=member_headers, json=_EVENT_BODY).json()["data"]["id"]
  assert (
      marketing_member_client.put(
          f"{EVENTS}/{eid}",
          headers=member_headers,
          json={"title": "Updated Title"},
      ).status_code
      == 200
  )
  assert marketing_member_client.delete(f"{EVENTS}/{eid}", headers=member_headers).status_code == 204


def test_cf313_annual_activity_title_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  r = marketing_member_client.post(
      ACTIVITIES,
      headers=member_headers,
      json={"title": "Annual Act", "date": "2023-09-15", "description": "desc"},
  )
  assert r.status_code == 201


def test_cf313_activity_missing_fields_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  assert marketing_member_client.post(ACTIVITIES, headers=member_headers, json={}).status_code == 422


def test_cf313_duplicate_activity_title_409(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  body = {"title": "Dup", "date": "2023-09-15"}
  assert marketing_member_client.post(ACTIVITIES, headers=member_headers, json=body).status_code == 201
  assert marketing_member_client.post(ACTIVITIES, headers=member_headers, json=body).status_code == 409


def test_cf313_get_activities_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  assert marketing_member_client.get(ACTIVITIES, headers=member_headers).status_code == 200


def test_cf313_get_activity_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  assert marketing_member_client.get(f"{ACTIVITIES}/{uuid.uuid4()}", headers=member_headers).status_code == 404


def test_cf313_campaign_duplicate_409(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  body = {"campaign_code": "C3-M9-Y26", "title": "Camp A"}
  assert marketing_member_client.post(ACTIVITIES, headers=member_headers, json=body).status_code == 201
  assert marketing_member_client.post(ACTIVITIES, headers=member_headers, json=body).status_code == 409


def test_cf313_metrics_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  assert marketing_member_client.get(EMAIL_PERF, headers=member_headers).status_code == 200
  assert (
      marketing_member_client.get(
          AUDIENCE, headers=member_headers, params={"campaign_code": "C3-M9-Y26"}
      ).status_code
      == 200
  )


def test_cf313_audience_missing_campaign_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  assert marketing_member_client.get(AUDIENCE, headers=member_headers).status_code == 422


def test_cf313_events_403_viewer(
    marketing_member_client: TestClient,
    other_user,
) -> None:
  headers = {"Authorization": f"Bearer {create_access_token(str(other_user.id))}"}
  assert marketing_member_client.post(EVENTS, headers=headers, json=_EVENT_BODY).status_code == 403


def test_cf313_unauthenticated_401(marketing_member_client: TestClient) -> None:
  assert marketing_member_client.get(EVENTS).status_code == 401


# --- CF-323 Holidays ---


def test_cf323_holiday_crud(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  body = {"holiday_name": "4th of July", "start_date": "2026-07-04", "end_date": "2026-07-04"}
  created = marketing_member_client.post(HOLIDAYS, headers=member_headers, json=body)
  assert created.status_code == 201
  hid = created.json()["data"]["id"]
  assert marketing_member_client.get(HOLIDAYS, headers=member_headers).status_code == 200
  assert (
      marketing_member_client.put(
          f"{HOLIDAYS}/{hid}",
          headers=member_headers,
          json={"holiday_name": "Independence Day"},
      ).status_code
      == 200
  )


def test_cf323_holiday_missing_fields_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  assert marketing_member_client.post(HOLIDAYS, headers=member_headers, json={}).status_code == 422


def test_cf323_holiday_duplicate_409(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  body = {"holiday_name": "Labor Day", "start_date": "2026-09-07", "end_date": "2026-09-07"}
  assert marketing_member_client.post(HOLIDAYS, headers=member_headers, json=body).status_code == 201
  assert marketing_member_client.post(HOLIDAYS, headers=member_headers, json=body).status_code == 409


def test_cf323_holiday_put_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  assert (
      marketing_member_client.put(
          f"{HOLIDAYS}/{uuid.uuid4()}",
          headers=member_headers,
          json={"holiday_name": "X"},
      ).status_code
      == 404
  )


def test_cf323_holidays_401(marketing_member_client: TestClient) -> None:
  assert marketing_member_client.get(HOLIDAYS).status_code == 401


def test_cf323_holidays_pagination(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  for i in range(5):
    marketing_member_client.post(
        HOLIDAYS,
        headers=member_headers,
        json={
            "holiday_name": f"Holiday {i}",
            "start_date": "2026-01-01",
            "end_date": "2026-01-01",
        },
    )
  r = marketing_member_client.get(HOLIDAYS, headers=member_headers, params={"limit": 2, "page": 3})
  assert r.status_code == 200
  data = r.json()["data"]
  assert data["total_count"] == 5
  assert len(data["holidays"]) == 1


# --- CF-318 Manage Activity ---


def test_cf318_manage_activity_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  r = marketing_member_client.post(ACTIVITIES, headers=member_headers, json=_MANAGE_ACTIVITY)
  assert r.status_code == 201
  assert r.json()["data"]["status"] == "active"


def test_cf318_manage_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  assert (
      marketing_member_client.post(
          ACTIVITIES, headers=member_headers, json={"activity_name": "Only"}
      ).status_code
      == 422
  )


def test_cf318_manage_409(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  assert marketing_member_client.post(ACTIVITIES, headers=member_headers, json=_MANAGE_ACTIVITY).status_code == 201
  assert marketing_member_client.post(ACTIVITIES, headers=member_headers, json=_MANAGE_ACTIVITY).status_code == 409


def test_cf318_manage_put_delete_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  fake = uuid.uuid4()
  assert marketing_member_client.put(f"{ACTIVITIES}/{fake}", headers=member_headers, json=_MANAGE_ACTIVITY).status_code == 404
  assert marketing_member_client.delete(f"{ACTIVITIES}/{fake}", headers=member_headers).status_code == 404


# --- CF-321 Categories ---


def test_cf321_category_crud(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  created = marketing_member_client.post(
      CATEGORIES,
      headers=member_headers,
      json={"category_name": "Email Campaigns", "description": "desc"},
  )
  assert created.status_code == 201
  cid = created.json()["data"]["id"]
  assert marketing_member_client.get(CATEGORIES, headers=member_headers).status_code == 200
  assert (
      marketing_member_client.put(
          f"{CATEGORIES}/{cid}",
          headers=member_headers,
          json={"category_name": "Email Campaigns", "description": "updated"},
      ).status_code
      == 200
  )
  assert marketing_member_client.delete(f"{CATEGORIES}/{cid}", headers=member_headers).status_code == 204


def test_cf321_category_422(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  assert marketing_member_client.post(CATEGORIES, headers=member_headers, json={}).status_code == 422


def test_cf321_category_409(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  body = {"category_name": "Dup Cat"}
  assert marketing_member_client.post(CATEGORIES, headers=member_headers, json=body).status_code == 201
  assert marketing_member_client.post(CATEGORIES, headers=member_headers, json=body).status_code == 409


def test_cf321_category_403(
    marketing_member_client: TestClient,
    other_user,
) -> None:
  headers = {"Authorization": f"Bearer {create_access_token(str(other_user.id))}"}
  assert marketing_member_client.post(CATEGORIES, headers=headers, json={"category_name": "X"}).status_code == 403


def test_cf321_category_delete_404(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  assert (
      marketing_member_client.delete(f"{CATEGORIES}/{uuid.uuid4()}", headers=member_headers).status_code
      == 404
  )


# --- CF-322 Users ---


def test_cf322_get_users_200(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    regular_user,
) -> None:
  r = marketing_member_client.get(USERS, headers=member_headers)
  assert r.status_code == 200
  row = next(u for u in r.json()["data"]["users"] if u["email"] == regular_user.email)
  # last_active is the last login (null until first login); set-on-login is covered in
  # tests/integration/test_auth_invite_flow.py.
  assert "last_active" in row
  assert row["email"] == regular_user.email


def test_cf322_invite_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  r = marketing_member_client.post(
      INVITE,
      headers=member_headers,
      json={
          "first_name": "Invite",
          "last_name": "New",
          "email": "invite.new@test.com",
          "role": "User",
          "terms_accepted": True,
      },
  )
  assert r.status_code == 201


def test_cf322_invite_409(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
    regular_user,
) -> None:
  r = marketing_member_client.post(
      INVITE,
      headers=member_headers,
      json={
          "first_name": "Dup",
          "last_name": "User",
          "email": regular_user.email,
          "role": "User",
          "terms_accepted": True,
      },
  )
  assert r.status_code == 409


# --- CF-325 Invite-user ---


def test_cf325_invite_201(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  r = marketing_member_client.post(
      INVITE,
      headers=member_headers,
      json={
          "first_name": "John",
          "last_name": "Doe",
          "email": "cf325.invite@test.com",
          "phone_number": "1234567890",
          "role": "Admin",
          "bio": "Bio text",
          "terms_accepted": True,
      },
  )
  assert r.status_code == 201
  data = r.json()["data"]
  assert data["first_name"] == "John"
  assert data["created_at"]


def test_cf325_users_403_other_role(
    marketing_member_client: TestClient,
    other_user,
) -> None:
  headers = {"Authorization": f"Bearer {create_access_token(str(other_user.id))}"}
  assert marketing_member_client.get(USERS, headers=headers).status_code == 403


def test_cf322_users_422_limit(
    marketing_member_client: TestClient,
    member_headers: dict[str, str],
) -> None:
  assert marketing_member_client.get(f"{USERS}?limit=0", headers=member_headers).status_code == 422


def test_cf322_users_401(marketing_member_client: TestClient) -> None:
  assert marketing_member_client.get(USERS).status_code == 401


# --- CF-309 Advance filters ---


def test_cf309_filters_401(marketing_member_client: TestClient) -> None:
  assert (
      marketing_member_client.post(
          FILTERS,
          json={
              "activity_categories": ["550e8400-e29b-41d4-a716-446655440001"],
              "activity_types": ["660e8400-e29b-41d4-a716-446655440001"],
              "email": "user@example.com",
          },
      ).status_code
      == 401
  )
