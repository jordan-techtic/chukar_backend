"""Manage-users API schemas."""

import re
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.models.user import User
from app.schemas.common import ApiSuccessResponse
from app.schemas.frontend_compat import FrontendUiFields
from app.schemas.pagination import PageMeta
from app.utils.datetime_parse import format_iso_datetime

MANAGEMENT_ROLES: frozenset[str] = frozenset({"Admin", "User"})

_PHONE_PATTERN = re.compile(r"^[+]?[0-9\s\-()]{7,25}$")


UserStatusLiteral = Literal["active", "invited", "inactive"]


def _management_role(user: User) -> str:
    return user.management_role if user.management_role in MANAGEMENT_ROLES else "User"


def _last_active(user: User) -> str | None:
    return format_iso_datetime(user.last_login_at) if user.last_login_at else None


class UserCreateRequest(BaseModel):
    """POST /marketing-team-member/users body (CF-322 contract: email + role)."""

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "examples": [
                {
                    "email": "john.doe@company.com",
                    "role": "Admin",
                }
            ]
        },
    )

    email: EmailStr = Field(
        ...,
        description="Email address for the invited user (stored lowercase, unique).",
        examples=["john.doe@company.com"],
    )
    role: Literal["Admin", "User"] = Field(
        ...,
        description="Management role assigned to the user.",
        examples=["Admin"],
    )

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        """Normalize email input."""
        if isinstance(value, str):
            return value.strip().lower()
        return value


class UserInviteRequest(BaseModel):
    """POST /marketing-team-member/invite body."""

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "examples": [
                {
                    "first_name": "John",
                    "last_name": "Doe",
                    "email": "john.doe@example.com",
                    "phone_number": "1234567890",
                    "role": "Admin",
                    "bio": "A brief bio about John.",
                    "terms_accepted": True,
                    "unrecognized_field": "ignored",
                    "unrecognized_fields": "ignored",
                }
            ]
        },
    )

    first_name: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Invited user's first name.",
        examples=["John"],
    )
    last_name: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Invited user's last name.",
        examples=["Doe"],
    )
    email: EmailStr = Field(
        ...,
        description="Email address for the invited user (must be unique).",
        examples=["john.doe@example.com"],
    )
    phone_number: str | None = Field(
        default=None,
        description="Optional phone number (digits, spaces, + prefix, or parentheses).",
        examples=["1234567890"],
    )
    role: Literal["Admin", "User"] = Field(
        ...,
        description="Management role assigned to the user.",
        examples=["Admin"],
    )
    bio: str | None = Field(
        default=None,
        max_length=250,
        description="Optional biography (max 250 characters).",
        examples=["A brief bio about John."],
    )
    terms_accepted: bool = Field(
        ...,
        description="Must be true to send an invite.",
        examples=[True],
    )

    @field_validator("first_name", "last_name", mode="before")
    @classmethod
    def strip_required_names(cls, value: object) -> object:
        """Trim whitespace from name fields."""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        """Normalize email input."""
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("phone_number", "bio", mode="before")
    @classmethod
    def normalize_optional_strings(cls, value: object) -> object | None:
        """Trim optional strings; blank becomes null."""
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @field_validator("phone_number")
    @classmethod
    def validate_phone_number(cls, value: str | None) -> str | None:
        """Validate optional phone format."""
        if value is None:
            return None
        if not _PHONE_PATTERN.match(value):
            raise ValueError("Invalid phone number format.")
        return value

    @field_validator("terms_accepted")
    @classmethod
    def terms_must_be_accepted(cls, value: bool) -> bool:
        """Require explicit terms acceptance before inviting."""
        if value is not True:
            raise ValueError("terms_accepted must be true.")
        return value


class InvitedUserData(FrontendUiFields):
    """Response payload after a successful user invitation."""

    id: str = Field(..., description="User UUID.")
    first_name: str = Field(..., description="User first name.")
    last_name: str = Field(..., description="User last name.")
    email: str = Field(..., description="User email address.")
    phone_number: str | None = Field(default=None, description="Optional phone number.")
    role: str = Field(..., description="Management role (Admin or User).", examples=["Admin"])
    roles: list[str] = Field(
        ...,
        description="Roles array for UI bindings.",
        examples=[["Admin"]],
    )
    bio: str | None = Field(default=None, description="Optional biography.")
    name: str = Field(..., description="Full display name for UI bindings.")
    created_at: str = Field(..., description="Creation timestamp (ISO 8601 UTC).")
    updated_at: str = Field(..., description="Last update timestamp (ISO 8601 UTC).")
    status: UserStatusLiteral = Field(
        default="invited",
        description="Account status; `invited` until the invite is accepted.",
    )
    email_sent: bool = Field(
        default=False,
        description="Whether the invite email was accepted by the email provider.",
    )

    @classmethod
    def from_user(cls, user: User, *, email_sent: bool = False) -> Self:
        """Map ORM user to invite response DTO."""
        display_name = f"{user.first_name} {user.last_name}".strip()
        management_role = _management_role(user)
        return cls(
            id=str(user.id),
            first_name=user.first_name,
            last_name=user.last_name,
            email=user.email,
            phone_number=user.phone_number,
            phone=user.phone_number,
            role=management_role,
            roles=[management_role],
            bio=user.bio,
            name=display_name,
            created_at=format_iso_datetime(user.created_at),
            updated_at=format_iso_datetime(user.updated_at),
            status=user.status.value,
            email_sent=email_sent,
        )


class ManagedUserData(FrontendUiFields):
    """User row for manage-users table."""

    id: str = Field(..., description="User UUID.")
    email: str = Field(..., description="User email address.")
    name: str = Field(..., description="Display name for the user list.")
    title: str = Field(..., description="Alias for display name in table title column.")
    role: str = Field(..., description="Management role (Admin or User).", examples=["Admin"])
    roles: list[str] = Field(
        ...,
        description="Roles array for UI bindings.",
        examples=[["Admin"]],
    )
    status: UserStatusLiteral = Field(
        ...,
        description="Account status: active, invited (invite not yet accepted) or inactive.",
        examples=["active"],
    )
    last_active: str | None = Field(
        default=None,
        description="Last login / token refresh (ISO 8601 UTC); null if never logged in.",
        examples=["2023-10-01T12:00:00Z"],
    )

    @classmethod
    def from_user(cls, user: User) -> Self:
        """Map ORM user to manage-users DTO."""
        display_name = f"{user.first_name} {user.last_name}".strip()
        management_role = _management_role(user)
        return cls(
            id=str(user.id),
            email=user.email,
            name=display_name,
            title=display_name,
            role=management_role,
            roles=[management_role],
            status=user.status.value,
            last_active=_last_active(user),
        )


class CreatedUserData(ManagedUserData):
    """POST /users and resend-invite payload: user row plus email delivery outcome."""

    email_sent: bool = Field(
        default=False,
        description="Whether the invite email was accepted by the email provider.",
    )

    @classmethod
    def from_invite(cls, user: User, *, email_sent: bool) -> Self:
        """Map ORM user plus send outcome."""
        base = ManagedUserData.from_user(user)
        return cls(**base.model_dump(), email_sent=email_sent)


class UserUpdateRequest(BaseModel):
    """PATCH /marketing-team-member/users/{id} body (Admin only)."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"examples": [{"role": "Admin"}, {"is_active": False}]},
    )

    role: Literal["Admin", "User"] | None = Field(
        default=None,
        description="New management role. Admin maps to the marketing-team-member app role.",
    )
    is_active: bool | None = Field(
        default=None,
        description="false deactivates (revokes tokens), true reactivates.",
    )

    @model_validator(mode="after")
    def require_change(self) -> Self:
        """At least one field must be provided."""
        if self.role is None and self.is_active is None:
            raise ValueError("Provide at least one of: role, is_active.")
        return self


class ManagedUserListData(BaseModel):
    """Paginated user list."""

    users: list[ManagedUserData] = Field(..., description="Users for the current page.")
    items: list[ManagedUserData] = Field(
        ...,
        description="Alias of users for standard pagination clients.",
    )
    total_count: int = Field(..., description="Total users matching the query.")
    page: int
    limit: int
    total: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def from_page(
        cls,
        users: list[User],
        *,
        total: int,
        page: int,
        limit: int,
    ) -> Self:
        """Build list response with pagination metadata."""
        mapped = [ManagedUserData.from_user(item) for item in users]
        meta = PageMeta.from_total(total=total, page=page, limit=limit)
        return cls(
            users=mapped,
            items=mapped,
            total_count=total,
            page=meta.page,
            limit=meta.limit,
            total=meta.total,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_previous=meta.has_previous,
        )


class UserInviteSuccessResponse(ApiSuccessResponse[InvitedUserData]):
    """201 response for POST /invite."""


class UserCreateSuccessResponse(ApiSuccessResponse[CreatedUserData]):
    """201 response for POST /users; 200 for resend-invite."""


class ManagedUserSuccessResponse(ApiSuccessResponse[ManagedUserData]):
    """200 response for PATCH /users/{id}."""


class MessageOnlySuccessResponse(ApiSuccessResponse[None]):
    """200 response carrying only a message (e.g. cancel invite)."""


class ManagedUserListSuccessResponse(ApiSuccessResponse[ManagedUserListData]):
    """200 response for user list."""