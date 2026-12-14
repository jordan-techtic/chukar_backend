"""Unit tests for activity service."""

from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.exceptions.domain import AppError, BadRequestError, ConflictError
from app.models.activity import Activity
from app.repositories.activity_repository import ActivityRepository
from app.schemas.activity import ActivityCreateRequest
from app.services.activity_service import ActivityService


@pytest.fixture
def activity_service() -> tuple[ActivityService, Session]:
    """Service backed by in-memory SQLite."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = session_factory()
    service = ActivityService(ActivityRepository(session))
    yield service, session
    session.close()
    Base.metadata.drop_all(engine)


def _valid_payload(**overrides: object) -> ActivityCreateRequest:
    data = {
        "activity_name": "Summer Campaign",
        "activity_type": "Blog",
        "description": "Objectives and channels",
        "end_date": "2023-12-31",
    }
    data.update(overrides)
    return ActivityCreateRequest(**data)


def test_create_activity_success(activity_service: tuple[ActivityService, Session]) -> None:
    """Valid payload creates an activity."""
    service, _session = activity_service
    activity = service.create_activity(_valid_payload(), created_by_id=None)
    assert activity.activity_name == "Summer Campaign"
    assert activity.activity_type == "Blog"
    assert activity.end_date == date(2023, 12, 31)
    assert activity.event_title == "Summer Campaign"


def test_create_activity_invalid_type(activity_service: tuple[ActivityService, Session]) -> None:
    """Unknown activity type returns 400."""
    service, _session = activity_service
    payload = _valid_payload(activity_type="Unknown")
    with pytest.raises(BadRequestError) as exc:
        service.create_activity(payload, created_by_id=None)
    assert exc.value.status_code == 400
    assert exc.value.code == "INVALID_ACTIVITY_TYPE"


def test_create_activity_invalid_end_date(
    activity_service: tuple[ActivityService, Session],
) -> None:
    """Invalid end date format returns 400."""
    service, _session = activity_service
    payload = _valid_payload(end_date="not-a-date")
    with pytest.raises(BadRequestError) as exc:
        service.create_activity(payload, created_by_id=None)
    assert exc.value.status_code == 400
    assert exc.value.code == "INVALID_END_DATE"


def test_create_activity_duplicate_title(activity_service: tuple[ActivityService, Session]) -> None:
    """Duplicate event title on same end date returns 409."""
    service, session = activity_service
    session.add(
        Activity(
            activity_name="Existing",
            date_range="2023-12-31",
            event_title="Launch Promo",
            event_subtitle="",
            activity_type="Event",
            description="Existing row",
            end_date=date(2023, 12, 31),
            is_active=True,
        )
    )
    session.commit()

    payload = _valid_payload(
        activity_name="Different Name",
        event_title="Launch Promo",
        end_date="2023-12-31",
    )
    with pytest.raises(ConflictError) as exc:
        service.create_activity(payload, created_by_id=None)
    assert exc.value.code == "ACTIVITY_ALREADY_EXISTS"


def test_create_activity_duplicate_name_same_date(
    activity_service: tuple[ActivityService, Session],
) -> None:
    """Duplicate activity name within the same end date returns 409."""
    service, session = activity_service
    session.add(
        Activity(
            activity_name="Repeat",
            date_range="2024-06-01",
            event_title="Other Title",
            event_subtitle="",
            activity_type="Blog",
            description="First",
            end_date=date(2024, 6, 1),
            is_active=True,
        )
    )
    session.commit()

    payload = _valid_payload(activity_name="Repeat", end_date="2024-06-01")
    with pytest.raises(ConflictError) as exc:
        service.create_activity(payload, created_by_id=None)
    assert exc.value.code == "ACTIVITY_ALREADY_EXISTS"


def test_create_calendar_activity_duplicate_name(
    activity_service: tuple[ActivityService, Session],
) -> None:
    """Calendar contract duplicate name returns ACTIVITY_NAME_EXISTS."""
    service, session = activity_service
    session.add(
        Activity(
            activity_name="Great Prosser Balloon Rally",
            date_range="Sep 1 - 30",
            event_title="Great Prosser Balloon Rally",
            event_subtitle="",
            activity_type="Event",
            description="",
            end_date=date(2023, 9, 30),
            is_active=True,
        )
    )
    session.commit()

    payload = ActivityCreateRequest(
        name="Great Prosser Balloon Rally",
        date_range="Sep 14 - 30",
    )
    with pytest.raises(ConflictError) as exc:
        service.create_activity(payload, created_by_id=None)
    assert exc.value.code == "ACTIVITY_NAME_EXISTS"


def test_update_calendar_activity(activity_service: tuple[ActivityService, Session]) -> None:
    """Update activity applies name and date_range."""
    from app.schemas.activity import ActivityUpdateRequest

    service, _session = activity_service
    created = service.create_activity(
        ActivityCreateRequest(name="Original", date_range="Sep 1 - 30"),
        created_by_id=None,
    )
    updated = service.update_activity(
        created.id,
        ActivityUpdateRequest(name="Updated", date_range="Sep 14 - 30", description="Note"),
    )
    assert updated.activity_name == "Updated"
    assert updated.date_range == "Sep 14 - 30"


def test_create_manage_activity_success(activity_service: tuple[ActivityService, Session]) -> None:
    """Manage-activity contract creates row with notes."""
    service, _session = activity_service
    payload = ActivityCreateRequest(
        activity_name="Email send",
        activity_type="Email send",
        notes="Audience notes",
    )
    activity = service.create_activity(payload, created_by_id=None)
    assert activity.activity_type == "Email send"
    assert activity.description == "Audience notes"


def test_create_manage_activity_duplicate_name(
    activity_service: tuple[ActivityService, Session],
) -> None:
    """Duplicate manage activity name raises conflict."""
    service, session = activity_service
    session.add(
        Activity(
            activity_name="Newsletter",
            date_range="2026-01-01",
            event_title="Newsletter",
            event_subtitle="",
            activity_type="Email send",
            description="",
            end_date=date(2026, 1, 1),
            is_active=True,
        )
    )
    session.commit()
    payload = ActivityCreateRequest(
        activity_name="Newsletter",
        activity_type="Blog post",
    )
    with pytest.raises(ConflictError) as exc:
        service.create_activity(payload, created_by_id=None)
    assert exc.value.code == "ACTIVITY_NAME_EXISTS"


def test_create_manage_activity_invalid_type(
    activity_service: tuple[ActivityService, Session],
) -> None:
    """Invalid manage activity type is a 422 (CF-318 lists no 400)."""
    service, _session = activity_service
    payload = ActivityCreateRequest(
        activity_name="Bad Type",
        activity_type="Invalid",
    )
    with pytest.raises(AppError) as exc:
        service.create_activity(payload, created_by_id=None)
    assert exc.value.status_code == 422
    assert exc.value.code == "INVALID_ACTIVITY_TYPE"


class _RecordingNotifications:
    def __init__(self) -> None:
        self.created: list[Activity] = []

    def notify_activity_created(self, activity: Activity) -> None:
        self.created.append(activity)


@pytest.mark.parametrize(
    "body",
    [
        {"activity_name": "Mgr", "activity_type": "Email send"},
        {
            "activity_name": "Popup",
            "activity_type": "Email send",
            "description": "d",
            "end_date": "2024-01-01",
        },
        {"name": "Cal", "date_range": "Sep 1 - 30", "activity_type": "Email send"},
    ],
)
def test_notification_sent_for_every_create_contract(
    activity_service: tuple[ActivityService, Session],
    body: dict,
) -> None:
    """Activity notifications fire on every create path, not only manage-activity."""
    service, _session = activity_service
    recorder = _RecordingNotifications()
    service._notifications = recorder  # type: ignore[assignment]
    created = service.create_activity(ActivityCreateRequest(**body), created_by_id=None)
    assert recorder.created == [created]


def test_activity_type_is_case_insensitive_and_canonicalised(
    activity_service: tuple[ActivityService, Session],
) -> None:
    """'email SEND' is stored as the canonical 'Email send'."""
    service, _session = activity_service
    created = service.create_activity(
        ActivityCreateRequest(activity_name="Case", activity_type="email SEND"),
        created_by_id=None,
    )
    assert created.activity_type == "Email send"