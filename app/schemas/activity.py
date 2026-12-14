"""Marketing activity API schemas.

Request length limits never exceed the DB column the value is stored in
(``app/models/activity.py``): ``activity_name`` / ``date_range`` String(120),
``event_title`` / ``event_subtitle`` String(100), ``activity_type`` String(64),
``campaign_code`` String(50), ``description`` Text. ``event_title`` is derived from the
activity name when omitted, so a name longer than 100 characters requires an explicit
``event_title`` (422 otherwise) — titles are never silently truncated.

Response DTOs deliberately carry no length/pattern constraints so that any stored row
can always be serialized.
"""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, field_validator, model_validator

from app.models.activity import Activity
from app.schemas.common import ApiSuccessResponse
from app.schemas.frontend_compat import FrontendUiFields
from app.schemas.pagination import PageMeta
from app.utils.date_range import validate_date_range_format
from app.utils.datetime_parse import format_iso_datetime, parse_iso_datetime

ACTIVITY_NAME_MAX_LENGTH = 120
EVENT_TITLE_MAX_LENGTH = 100
EVENT_SUBTITLE_MAX_LENGTH = 100
ACTIVITY_TYPE_MAX_LENGTH = 64
CAMPAIGN_CODE_MAX_LENGTH = 50
DATE_RANGE_MAX_LENGTH = 120
DESCRIPTION_MAX_LENGTH = 500
NOTES_MAX_LENGTH = 2000

ALLOWED_ACTIVITY_TYPES: frozenset[str] = frozenset(
    {
        "Blog",
        "Event",
        "Offers and Campaigns",
        "Stories and Sends",
        "Seasonal Priorities",
    }
)

MANAGE_ACTIVITY_TYPES: frozenset[str] = frozenset(
    {
        "Blog post",
        "Email send",
        "SMS send",
        "Social post",
    }
)

# Built-in activity types accepted on every create/update path, in addition to the
# active rows of the configurable ``activity_types`` table (see ActivityService).
BUILTIN_ACTIVITY_TYPES: frozenset[str] = ALLOWED_ACTIVITY_TYPES | MANAGE_ACTIVITY_TYPES

DEFAULT_ACTIVITY_TYPE = "Event"

ALLOWED_ACTIVITY_SORT_FIELDS: frozenset[str] = frozenset(
    {"name", "date_range", "end_date", "created_at"},
)

ActivityCreateContract = Literal[
    "campaign",
    "annual",
    "calendar",
    "event_popup",
    "manage",
    "popup",
]
ActivityUpdateContract = Literal["calendar", "manage", "annual"]

_STRIPPED_FIELDS = (
    "name",
    "title",
    "activity_name",
    "activity_type",
    "event_title",
    "event_subtitle",
    "date_range",
    "campaign_code",
    "date",
    "end_date",
)


def _strip(value: object) -> object:
    if isinstance(value, str):
        return value.strip()
    return value


def _resolve_event_title(name: str, explicit: str | None, *, field: str) -> str:
    """Return the event title, derived from ``name`` when not supplied explicitly."""
    if explicit:
        return explicit
    if len(name) > EVENT_TITLE_MAX_LENGTH:
        raise ValueError(
            f"{field} is longer than {EVENT_TITLE_MAX_LENGTH} characters; provide an "
            f"event_title of at most {EVENT_TITLE_MAX_LENGTH} characters.",
        )
    return name


def _check_iso_date(value: str | None) -> str | None:
    if value is None:
        return None
    try:
        parse_iso_datetime(value)
    except ValueError as exc:
        raise ValueError("date must be an ISO 8601 date or datetime.") from exc
    return value


def _check_date_range(value: str | None) -> str | None:
    if value is None:
        return None
    return validate_date_range_format(value)


class ActivityCreateRequest(BaseModel):
    """POST /marketing-team-member/activities body (all supported screen contracts).

    Contract precedence (first match wins):

    1. ``campaign``: ``campaign_code`` + ``title`` (no date fields).
    2. ``annual`` (CF-313): ``title`` + ``date``.
    3. ``calendar`` (CF-311): ``name`` + ``date_range``.
    4. ``event_popup`` (CF-315 second contract): ``event_title`` + ``event_subtitle`` +
       ``activity_type`` (no ``activity_name``); optional ``end_date``/``description``.
    5. ``manage`` (CF-318): ``activity_name`` + ``activity_type`` (no ``end_date``);
       optional ``notes`` (``description`` is accepted as an alias).
    6. ``popup`` (CF-315): ``activity_name`` + ``activity_type`` + ``description`` +
       ``end_date``.
    """

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "examples": [
                {
                    "title": "Great Prosser Balloon Rally",
                    "date": "2023-09-01T00:00:00Z",
                    "description": "A fun balloon rally event.",
                },
                {
                    "name": "Great Prosser Balloon Rally",
                    "date_range": "Sep 1 - 30",
                    "description": "A fun balloon rally event.",
                },
                {
                    "campaign_code": "C3-M9-Y26",
                    "title": "Autumn Email Push",
                    "description": "Seasonal sends.",
                },
                {
                    "activity_name": "Activity Name",
                    "activity_type": "Blog",
                    "description": "Describe key objectives, milestones and channels...",
                    "end_date": "2023-12-31",
                    "full_name": "Jane Doe",
                },
                {
                    "event_title": "Spring Launch",
                    "event_subtitle": "Q2 kickoff",
                    "activity_type": "Blog",
                },
                {
                    "activity_name": "Q4 Newsletter",
                    "activity_type": "Email send",
                    "notes": "Send email to subscribers",
                },
            ]
        },
    )

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=EVENT_TITLE_MAX_LENGTH,
        description="Annual calendar / campaign activity title (stored as event_title).",
        examples=["Great Prosser Balloon Rally"],
    )
    date: str | None = Field(
        default=None,
        description="Activity date in ISO 8601 format (annual calendar contract).",
        examples=["2023-09-01T00:00:00Z"],
    )
    campaign_code: str | None = Field(
        default=None,
        min_length=1,
        max_length=CAMPAIGN_CODE_MAX_LENGTH,
        description="Unique campaign code (required for campaign contract; optional otherwise).",
        examples=["C3-M9-Y26"],
    )
    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=ACTIVITY_NAME_MAX_LENGTH,
        description="Calendar activity name (monthly profile menu contract).",
        examples=["Great Prosser Balloon Rally"],
    )
    date_range: str | None = Field(
        default=None,
        min_length=1,
        max_length=DATE_RANGE_MAX_LENGTH,
        description=(
            "Display date range label: 'Sep 1 - 30', 'Sep 28 - Oct 3', 'Dec 28 - Jan 3', "
            "'Sep 1 - 30, 2026' or ISO 'YYYY-MM-DD'. Without a year, the nearest "
            "upcoming occurrence (not yet ended, UTC) is used."
        ),
        examples=["Sep 1 - 30"],
    )
    activity_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=ACTIVITY_NAME_MAX_LENGTH,
        description="Display name (create-activity-popup / manage-activity contracts).",
        examples=["Activity Name"],
    )
    activity_type: str | None = Field(
        default=None,
        min_length=1,
        max_length=ACTIVITY_TYPE_MAX_LENGTH,
        description=(
            "Type of activity: an active activity_types entry or a built-in type "
            "(Blog, Event, Offers and Campaigns, Stories and Sends, Seasonal Priorities, "
            "Blog post, Email send, SMS send, Social post)."
        ),
        examples=["Blog"],
    )
    description: str | None = Field(
        default=None,
        max_length=DESCRIPTION_MAX_LENGTH,
        description="Activity description.",
        examples=["Describe key objectives, milestones and channels..."],
    )
    end_date: str | None = Field(
        default=None,
        description="Activity end date in ISO 8601 calendar format (YYYY-MM-DD).",
        examples=["2023-12-31"],
    )
    full_name: str | None = Field(
        default=None,
        max_length=200,
        description="Optional submitter name from the Figma form (not stored).",
        examples=["Jane Doe"],
    )
    event_title: str | None = Field(
        default=None,
        min_length=1,
        max_length=EVENT_TITLE_MAX_LENGTH,
        description=(
            "Calendar event title; defaults to the activity name when omitted "
            "(required when the name exceeds 100 characters)."
        ),
        examples=["Activity Name"],
    )
    event_subtitle: str | None = Field(
        default=None,
        max_length=EVENT_SUBTITLE_MAX_LENGTH,
        description="Subtitle shown with the event title (required for the event popup).",
        examples=["Q4 launch"],
    )
    notes: str | None = Field(
        default=None,
        max_length=NOTES_MAX_LENGTH,
        description="Optional notes for manage-activity screen (Email subject or audience notes).",
        examples=["Send email to subscribers"],
    )

    @field_validator(*_STRIPPED_FIELDS, mode="before")
    @classmethod
    def strip_strings(cls, value: object) -> object:
        """Trim string inputs."""
        return _strip(value)

    @field_validator("date_range")
    @classmethod
    def check_date_range(cls, value: str | None) -> str | None:
        """Strictly parse date_range (422 on invalid input)."""
        return _check_date_range(value)

    @field_validator("date")
    @classmethod
    def check_date(cls, value: str | None) -> str | None:
        """Require an ISO 8601 date/datetime."""
        return _check_iso_date(value)

    _contract: ActivityCreateContract | None = PrivateAttr(default=None)

    def contract(self) -> ActivityCreateContract:
        """
        Return which screen contract this payload uses.

        Detected once on the raw input (before derived fields such as ``activity_name``
        are filled in) and cached, so the service dispatches on the same contract the
        validator checked.
        """
        if self._contract is not None:
            return self._contract
        return self._detect_contract()

    def _detect_contract(self) -> ActivityCreateContract:
        if self.is_campaign_contract():
            return "campaign"
        if self.is_annual_date_contract():
            return "annual"
        if self.is_calendar_contract():
            return "calendar"
        if self.is_event_popup_contract():
            return "event_popup"
        if self.is_manage_activity_contract():
            return "manage"
        return "popup"

    @model_validator(mode="after")
    def normalize_contract(self) -> Self:
        """Validate required fields per contract and fill derived fields."""
        contract = self._detect_contract()
        self._contract = contract

        if contract in ("campaign", "annual"):
            if not self.title:
                raise ValueError("title is required.")
            if contract == "campaign" and not self.campaign_code:
                raise ValueError("campaign_code is required.")
            if contract == "annual" and not self.date:
                raise ValueError("date is required.")
            if self.description is None:
                object.__setattr__(self, "description", "")
            object.__setattr__(self, "activity_name", self.title)
            object.__setattr__(self, "event_title", self.event_title or self.title)

        elif contract == "calendar":
            if not self.name:
                raise ValueError("name is required.")
            if not self.date_range:
                raise ValueError("date_range is required.")
            object.__setattr__(self, "activity_name", self.name)
            object.__setattr__(
                self,
                "event_title",
                _resolve_event_title(self.name, self.event_title, field="name"),
            )
            if self.description is None:
                object.__setattr__(self, "description", "")

        elif contract == "event_popup":
            event_title = self.event_title or ""
            if not event_title:
                raise ValueError("event_title is required.")
            if not self.event_subtitle:
                raise ValueError("event_subtitle is required.")
            if not self.activity_type:
                raise ValueError("activity_type is required.")
            object.__setattr__(self, "activity_name", event_title)
            if self.description is None:
                object.__setattr__(self, "description", "")

        elif contract == "manage":
            if not self.activity_name:
                raise ValueError("activity_name is required.")
            if not self.activity_type:
                raise ValueError("activity_type is required.")
            # `notes` is the manage-screen field; `description` is accepted as an alias
            # and must not be overwritten with "" when notes are omitted.
            text = self.notes if self.notes is not None else (self.description or "")
            object.__setattr__(self, "notes", text)
            object.__setattr__(self, "description", text)
            object.__setattr__(
                self,
                "event_title",
                _resolve_event_title(self.activity_name, self.event_title, field="activity_name"),
            )

        else:
            if not self.activity_name:
                raise ValueError("activity_name is required.")
            if not self.activity_type:
                raise ValueError("activity_type is required.")
            if not self.description:
                raise ValueError("description is required.")
            if not self.end_date:
                raise ValueError("end_date is required.")
            object.__setattr__(
                self,
                "event_title",
                _resolve_event_title(self.activity_name, self.event_title, field="activity_name"),
            )

        if self.event_subtitle is None:
            object.__setattr__(self, "event_subtitle", "")
        return self

    def is_calendar_contract(self) -> bool:
        """True when the monthly-calendar name/date_range contract is used."""
        return self.date_range is not None

    def is_annual_date_contract(self) -> bool:
        """True when the annual calendar title/date contract is used."""
        return self.date is not None and self.date_range is None and self.end_date is None

    def is_campaign_contract(self) -> bool:
        """True when creating a campaign-scoped marketing activity."""
        return (
            self.campaign_code is not None
            and self.date_range is None
            and self.end_date is None
            and self.date is None
        )

    def is_event_popup_contract(self) -> bool:
        """True for the CF-315 event_title / event_subtitle / activity_type payload."""
        return (
            self.event_title is not None
            and self.activity_name is None
            and self.name is None
            and self.title is None
            and self.date_range is None
            and self.date is None
            and self.campaign_code is None
        )

    def is_manage_activity_contract(self) -> bool:
        """True for manage-activity screen create payload."""
        return (
            self.activity_name is not None
            and self.activity_type is not None
            and self.end_date is None
            and self.date_range is None
            and self.date is None
            and self.campaign_code is None
            and self.title is None
            and self.name is None
        )


class ActivityUpdateRequest(BaseModel):
    """PUT /marketing-team-member/activities/{id} body.

    Contracts (first match wins):

    * ``calendar`` (CF-311): ``name`` + ``date_range`` [+ ``description``].
    * ``manage`` (CF-318): ``activity_name`` + ``activity_type`` [+ ``notes``/``description``].
    * ``annual`` (CF-313): any of ``title``, ``description``, ``date`` (all optional).

    ``event_title`` and ``activity_type`` are optional on every contract.
    """

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "examples": [
                {
                    "activity_name": "Q4 Newsletter",
                    "activity_type": "Email send",
                    "notes": "Updated audience notes",
                },
                {
                    "name": "Great Prosser Balloon Rally",
                    "date_range": "Sep 14 - 30",
                    "description": "Updated",
                },
                {
                    "title": "Great Prosser Balloon Rally",
                    "description": "Updated",
                    "date": "2023-09-01T00:00:00Z",
                },
            ]
        },
    )

    activity_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=ACTIVITY_NAME_MAX_LENGTH,
        description="Updated activity name (manage-activity contract).",
        examples=["Q4 Newsletter"],
    )
    activity_type: str | None = Field(
        default=None,
        min_length=1,
        max_length=ACTIVITY_TYPE_MAX_LENGTH,
        description="Updated activity type (required for manage-activity contract).",
        examples=["Email send"],
    )
    notes: str | None = Field(
        default=None,
        max_length=NOTES_MAX_LENGTH,
        description="Updated notes (manage-activity contract).",
        examples=["Updated audience notes"],
    )
    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=ACTIVITY_NAME_MAX_LENGTH,
        description="Updated activity name (monthly calendar contract).",
        examples=["Great Prosser Balloon Rally"],
    )
    date_range: str | None = Field(
        default=None,
        min_length=1,
        max_length=DATE_RANGE_MAX_LENGTH,
        description="Updated display date range (monthly calendar contract).",
        examples=["Sep 14 - 30"],
    )
    description: str | None = Field(
        default=None,
        max_length=DESCRIPTION_MAX_LENGTH,
        description="Optional updated description.",
    )
    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=EVENT_TITLE_MAX_LENGTH,
        description="Updated title (annual calendar contract).",
        examples=["Great Prosser Balloon Rally"],
    )
    date: str | None = Field(
        default=None,
        description="Updated activity date in ISO 8601 (annual calendar contract).",
        examples=["2023-09-01T00:00:00Z"],
    )
    event_title: str | None = Field(
        default=None,
        min_length=1,
        max_length=EVENT_TITLE_MAX_LENGTH,
        description="Updated event title; defaults to the new name when omitted.",
    )

    @field_validator(
        "activity_name",
        "activity_type",
        "name",
        "date_range",
        "title",
        "date",
        "event_title",
        mode="before",
    )
    @classmethod
    def strip_fields(cls, value: object) -> object:
        """Trim inputs."""
        return _strip(value)

    @field_validator("date_range")
    @classmethod
    def check_date_range(cls, value: str | None) -> str | None:
        """Strictly parse date_range (422 on invalid input)."""
        return _check_date_range(value)

    @field_validator("date")
    @classmethod
    def check_date(cls, value: str | None) -> str | None:
        """Require an ISO 8601 date/datetime."""
        return _check_iso_date(value)

    def contract(self) -> ActivityUpdateContract | None:
        """Return which update contract this payload uses (None when undetermined)."""
        if self.is_calendar_update():
            return "calendar"
        if self.is_manage_update():
            return "manage"
        if self.is_annual_update():
            return "annual"
        return None

    @model_validator(mode="after")
    def validate_contract(self) -> Self:
        """Require the fields of one update contract and derive event_title."""
        contract = self.contract()
        if contract == "calendar":
            if not self.name:
                raise ValueError("name is required.")
            if not self.date_range:
                raise ValueError("date_range is required.")
            object.__setattr__(
                self,
                "event_title",
                _resolve_event_title(self.name, self.event_title, field="name"),
            )
            return self

        if contract == "manage":
            if not self.activity_name:
                raise ValueError("activity_name is required.")
            if not self.activity_type:
                raise ValueError("activity_type is required.")
            object.__setattr__(
                self,
                "event_title",
                _resolve_event_title(self.activity_name, self.event_title, field="activity_name"),
            )
            return self

        if contract == "annual":
            if self.title is not None and self.event_title is None:
                object.__setattr__(self, "event_title", self.title)
            return self

        raise ValueError(
            "Provide manage-activity fields (activity_name, activity_type), "
            "calendar fields (name, date_range), or annual fields (title, description, date).",
        )

    def is_calendar_update(self) -> bool:
        """True when updating via monthly calendar contract."""
        return self.name is not None or self.date_range is not None

    def is_manage_update(self) -> bool:
        """True when updating via manage-activity contract."""
        return self.activity_name is not None and not self.is_calendar_update()

    def is_annual_update(self) -> bool:
        """True when updating via the annual calendar contract (CF-313)."""
        return (
            not self.is_calendar_update()
            and self.activity_name is None
            and any(
                value is not None
                for value in (self.title, self.date, self.description, self.event_title)
            )
        )


class ActivityListQuery(BaseModel):
    """Query parameters for listing activities."""

    search: str | None = Field(default=None, description="Search name, date range, or description.")
    page: int = Field(default=1, ge=1, description="Page number (1-based).")
    limit: int = Field(default=20, ge=1, le=100, description="Page size (max 100).")
    sort: Literal["name", "date_range", "end_date", "created_at"] = Field(
        default="created_at",
        description="Sort field (allow-listed).",
    )

    @property
    def offset(self) -> int:
        """SQL offset for the current page."""
        return (self.page - 1) * self.limit


class ActivityData(FrontendUiFields):
    """Activity payload for clients."""

    id: str = Field(
        ...,
        description="Activity UUID.",
        examples=["550e8400-e29b-41d4-a716-446655440000"],
    )
    name: str = Field(
        ...,
        description="Activity display name.",
        examples=["Great Prosser Balloon Rally"],
    )
    date_range: str = Field(..., description="Display date range label.", examples=["Sep 1 - 30"])
    activity_name: str = Field(..., description="Activity display name.")
    activity_type: str = Field(..., description="Activity type name.")
    description: str = Field(..., description="Activity description.")
    end_date: str = Field(..., description="End date YYYY-MM-DD.")
    event_title: str = Field(..., description="Calendar event title.")
    event_subtitle: str = Field(..., description="Calendar event subtitle.")
    title: str = Field(..., description="Alias of event_title for calendar UI.")
    date: str | None = Field(
        default=None,
        description="Scheduled activity date in ISO 8601 when available.",
        examples=["2023-09-01T00:00:00Z"],
    )
    campaign_code: str | None = Field(
        default=None,
        description="Unique campaign code when set.",
        examples=["C3-M9-Y26"],
    )
    notes: str = Field(
        ...,
        description="Activity notes (manage-activity table).",
        examples=["Send email to subscribers"],
    )
    status: Literal["active", "inactive"] = Field(
        ...,
        description="Activity status.",
        examples=["active"],
    )
    created_date: str = Field(
        ...,
        description="Activity created timestamp (ISO 8601 UTC).",
        examples=["2023-09-10T00:00:00Z"],
    )

    @classmethod
    def from_activity(cls, activity: Activity) -> Self:
        """Map ORM entity to response DTO."""
        scheduled = activity.scheduled_date or activity.end_date
        date_value = f"{scheduled.isoformat()}T00:00:00Z"
        return cls(
            id=str(activity.id),
            name=activity.activity_name,
            date_range=activity.date_range,
            activity_name=activity.activity_name,
            activity_type=activity.activity_type,
            description=activity.description,
            end_date=activity.end_date.isoformat(),
            event_title=activity.event_title,
            event_subtitle=activity.event_subtitle,
            title=activity.event_title,
            date=date_value,
            campaign_code=activity.campaign_code,
            notes=activity.description,
            status="active" if activity.is_active else "inactive",
            created_date=format_iso_datetime(activity.created_at),
        )


class ActivityListData(BaseModel):
    """Paginated activity list."""

    activities: list[ActivityData] = Field(..., description="Activities for the current page.")
    items: list[ActivityData] = Field(
        ...,
        description="Alias of activities for pagination clients.",
    )
    total_count: int = Field(..., description="Total activities matching the query.")
    page: int
    limit: int
    total: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def from_page(
        cls,
        activities: list[Activity],
        *,
        total: int,
        page: int,
        limit: int,
    ) -> Self:
        """Build list response with pagination metadata."""
        mapped = [ActivityData.from_activity(item) for item in activities]
        meta = PageMeta.from_total(total=total, page=page, limit=limit)
        return cls(
            activities=mapped,
            items=mapped,
            total_count=total,
            page=meta.page,
            limit=meta.limit,
            total=meta.total,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_previous=meta.has_previous,
        )


class ActivityCreateSuccessResponse(ApiSuccessResponse[ActivityData]):
    """201 response for activity creation."""


class ActivityUpdateSuccessResponse(ApiSuccessResponse[ActivityData]):
    """200 response for activity update."""


class ActivityListSuccessResponse(ApiSuccessResponse[ActivityListData]):
    """200 response for activity list."""


class ActivityDetailSuccessResponse(ApiSuccessResponse[ActivityData]):
    """200 response for a single activity."""