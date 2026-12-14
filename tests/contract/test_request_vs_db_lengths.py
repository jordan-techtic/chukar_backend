"""Contract: request schemas must never accept a string longer than its DB column.

SQLite (used by the test suite) does NOT enforce ``VARCHAR(n)`` lengths, PostgreSQL
does: an over-long value passes every test and then raises ``StringDataRightTruncation``
(HTTP 500) in production. This explicit table maps request fields to the
``String(n)`` column they are persisted into, and requires the request to reject
anything longer, either via ``max_length`` or (for format-validated fields such as
emails/phones/colors) by actually rejecting an over-long probe value.

When you add a request field that is stored in a ``String(n)`` column, add it here.
"""

import importlib
import types
import typing
from typing import Any

import pytest
from pydantic import BaseModel, ValidationError
from sqlalchemy import String

from app.models.activity import Activity
from app.models.activity_type import ActivityType
from app.models.calendar_event import CalendarEvent
from app.models.calendar_note import CalendarNote
from app.models.category import Category
from app.models.holiday import Holiday
from app.models.marketing_calendar_filter import MarketingCalendarFilter
from app.models.social_post import SocialPost
from app.models.user import User

# (schema "module:Class", ORM model, {request field: model column})
MAPPINGS: list[tuple[str, type, dict[str, str]]] = [
    ("category:CategoryCreateRequest", Category, {"category_name": "category_name"}),
    ("category:CategoryUpdateRequest", Category, {"category_name": "category_name"}),
    ("holiday:HolidayCreateRequest", Holiday, {"holiday_name": "holiday_name"}),
    ("holiday:HolidayUpdateRequest", Holiday, {"holiday_name": "holiday_name"}),
    (
        "activity_type:ActivityTypeCreateRequest",
        ActivityType,
        {
            "activity_name": "activity_name",
            "email_subject_or_audience_notes": "email_subject_or_audience_notes",
            "color": "color",
            "category": "category",
        },
    ),
    (
        "activity:ActivityCreateRequest",
        Activity,
        {
            "activity_name": "activity_name",
            "name": "activity_name",
            "date_range": "date_range",
            "event_title": "event_title",
            "event_subtitle": "event_subtitle",
            "activity_type": "activity_type",
            "campaign_code": "campaign_code",
        },
    ),
    (
        "activity:ActivityUpdateRequest",
        Activity,
        {
            "activity_name": "activity_name",
            "name": "activity_name",
            "date_range": "date_range",
            "activity_type": "activity_type",
        },
    ),
    (
        "calendar_event:EventCreateRequest",
        CalendarEvent,
        {"title": "title", "campaign_code": "campaign_code"},
    ),
    (
        "calendar_event:EventUpdateRequest",
        CalendarEvent,
        {"title": "title", "campaign_code": "campaign_code"},
    ),
    ("calendar_note:CalendarNoteCreateRequest", CalendarNote, {"title": "title"}),
    ("calendar_note:CalendarNoteUpdateRequest", CalendarNote, {"title": "title"}),
    ("calendar_note:MarketingNoteCreateRequest", CalendarNote, {"title": "title"}),
    ("calendar_note:MarketingNoteUpdateRequest", CalendarNote, {"title": "title"}),
    (
        "social_post:SocialPostCreateRequest",
        SocialPost,
        {"title": "title", "image_url": "image_url"},
    ),
    (
        "social_post:SocialPostUpdateRequest",
        SocialPost,
        {"title": "title", "image_url": "image_url"},
    ),
    (
        "marketing_team_member_user:UserInviteRequest",
        User,
        {
            "first_name": "first_name",
            "last_name": "last_name",
            "email": "email",
            "phone_number": "phone_number",
        },
    ),
    ("marketing_team_member_user:UserCreateRequest", User, {"email": "email"}),
    (
        "marketing_team_member_profile:ProfileUpdateRequest",
        User,
        {
            "first_name": "first_name",
            "last_name": "last_name",
            "email": "email",
            "phone_number": "phone_number",
        },
    ),
    (
        "marketing_calendar_filter:CalendarFilterApplyRequest",
        MarketingCalendarFilter,
        {"email": "email"},
    ),
]


def _probe(column_length: int, kind: str) -> str:
    """A syntactically plausible value that is one char longer than the column."""
    n = column_length + 1
    if kind == "email":
        local = "a" * 64
        domain_len = max(n - len(local) - 1 - 4, 1)
        labels = []
        while domain_len > 0:
            size = min(domain_len, 63)
            labels.append("b" * size)
            domain_len -= size + 1
        return f"{local}@{'.'.join(labels)}.com"
    if kind == "phone_number":
        return "+1" + "5" * (n - 2)
    if kind == "color":
        return "#" + "a" * (n - 1)
    if kind == "image_url":
        return "https://example.com/" + "p" * (n - len("https://example.com/"))
    return "x" * n


def _schema(path: str) -> type[BaseModel]:
    module_name, class_name = path.split(":")
    return getattr(importlib.import_module(f"app.schemas.{module_name}"), class_name)


def _declared_max_length(field: Any) -> int | None:
    lengths = [
        meta.max_length for meta in field.metadata if getattr(meta, "max_length", None)
    ]
    return min(lengths) if lengths else None


def _is_textual(annotation: Any) -> bool:
    if annotation is str:
        return True
    origin = typing.get_origin(annotation)
    if origin in (typing.Union, types.UnionType, typing.Annotated):
        return any(_is_textual(arg) for arg in typing.get_args(annotation))
    # EmailStr / HttpUrl and friends are str-like inputs too.
    return getattr(annotation, "__name__", "") in {"EmailStr", "HttpUrl", "AnyUrl"}


def _cases() -> list[Any]:
    cases = []
    for schema_path, model, fields in MAPPINGS:
        for field_name, column_name in fields.items():
            cases.append(
                pytest.param(
                    schema_path,
                    model,
                    field_name,
                    column_name,
                    id=f"{schema_path}.{field_name}->{model.__tablename__}.{column_name}",
                )
            )
    return cases


# Fields the ticket requires to be rejected by the service with 400 (not schema 422).
# Each must have an API test proving the over-long value never reaches the DB.
SERVICE_ENFORCED: dict[tuple[str, str], str] = {
    ("activity_type:ActivityTypeCreateRequest", "email_subject_or_audience_notes"): (
        "CF-319: >255 chars must return 400 (tests/integration/test_activity_types.py)"
    ),
}


@pytest.mark.parametrize(("schema_path", "model", "field_name", "column_name"), _cases())
def test_request_field_bounded_by_column(
    schema_path: str, model: type, field_name: str, column_name: str
) -> None:
    if (schema_path, field_name) in SERVICE_ENFORCED:
        pytest.skip(SERVICE_ENFORCED[(schema_path, field_name)])
    schema = _schema(schema_path)
    assert field_name in schema.model_fields, f"{schema_path} has no field {field_name!r}"
    column = model.__table__.columns[column_name]
    assert isinstance(column.type, String) and column.type.length, (
        f"{model.__tablename__}.{column_name} is not a bounded String column"
    )
    column_length = column.type.length
    field = schema.model_fields[field_name]
    assert _is_textual(field.annotation), f"{schema_path}.{field_name} is not a string field"

    declared = _declared_max_length(field)
    if declared is not None:
        assert declared <= column_length, (
            f"{schema_path}.{field_name} max_length={declared} exceeds "
            f"{model.__tablename__}.{column_name} String({column_length})"
        )
        return

    # No declared max_length: the schema must still reject an over-long value.
    key = field.alias or field_name
    probe = _probe(column_length, column_name)
    try:
        schema.model_validate({key: probe})
    except ValidationError as exc:
        rejected = {str(err["loc"][0]) for err in exc.errors() if err["loc"]}
        if key in rejected or field_name in rejected:
            return
    pytest.fail(
        f"{schema_path}.{field_name} accepts {len(probe)} chars but "
        f"{model.__tablename__}.{column_name} is String({column_length}); add max_length"
    )


def test_mapping_table_covers_known_request_schemas() -> None:
    """Every mapped schema/model pair resolves (guards against silent renames)."""
    for schema_path, model, fields in MAPPINGS:
        schema = _schema(schema_path)
        for field_name, column_name in fields.items():
            assert field_name in schema.model_fields, (schema_path, field_name)
            assert column_name in model.__table__.columns, (model.__tablename__, column_name)
