"""Marketing Team Member my-profile request and response schemas."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Self

if TYPE_CHECKING:
    from app.models.user import User

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import password_max_bytes
from app.schemas.auth import TokenPairData
from app.schemas.common import ApiSuccessResponse
from app.schemas.frontend_compat import FrontendUiFields

_PHONE_PATTERN = re.compile(r"^[+]?[0-9\s\-()]{7,25}$")


class ProfileUpdateRequest(BaseModel):
    """PUT /marketing-team-member/profile body."""

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "examples": [
                {
                    "first_name": "Amy",
                    "last_name": "Morse",
                    "email": "amy.morse@calendarflow.io",
                    "phone_number": "+01 54545 45454",
                    "bio": "Tell us about yourself...",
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
        description="User first name.",
        examples=["Amy"],
    )
    last_name: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="User last name.",
        examples=["Morse"],
    )
    email: EmailStr = Field(
        ...,
        description="Contact email address.",
        examples=["amy.morse@calendarflow.io"],
    )
    phone_number: str | None = Field(
        default=None,
        description="Optional phone number (formatted digits, spaces, or + prefix).",
        examples=["+01 54545 45454"],
    )
    bio: str | None = Field(
        default=None,
        max_length=500,
        description="Optional short biography.",
        examples=["Tell us about yourself..."],
    )
    current_password: str | None = Field(
        default=None,
        description=(
            "Required only when `email` changes (re-authentication). Wrong or missing "
            "value returns 400."
        ),
    )

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        """Emails are stored and compared lowercase."""
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("current_password")
    @classmethod
    def current_password_max_bytes(cls, value: str | None) -> str | None:
        """Reject passwords bcrypt cannot process."""
        return password_max_bytes(value) if value is not None else None

    @field_validator("first_name", "last_name", mode="before")
    @classmethod
    def strip_required_names(cls, value: object) -> object:
        """Trim whitespace from name fields."""
        if isinstance(value, str):
            return value.strip()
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


class PasswordChangeRequest(BaseModel):
    """PATCH /marketing-team-member/profile/password body."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "current_password": "Str0ng!Pass",
                    "new_password": "NewStr0ng!Pass",
                    "confirm_password": "NewStr0ng!Pass",
                }
            ]
        },
    )

    current_password: str = Field(..., min_length=1, description="Existing account password.")
    new_password: str = Field(
        ...,
        min_length=8,
        description="New password (min 8 chars, upper, lower, digit, special).",
    )
    confirm_password: str = Field(..., min_length=1, description="Must match new_password.")

    @field_validator("current_password", "new_password", "confirm_password")
    @classmethod
    def max_72_bytes(cls, value: str) -> str:
        """bcrypt limit: at most 72 UTF-8 bytes (422 instead of a 500)."""
        return password_max_bytes(value)


class ProfileData(FrontendUiFields):
    """Profile fields returned after a successful update."""

    id: str = Field(..., description="User UUID.")
    first_name: str
    last_name: str
    email: EmailStr
    phone_number: str | None = None
    bio: str | None = None
    role: str = Field(..., description="User role slug.", examples=["marketing-team-member"])
    name: str = Field(..., description="Full display name for UI bindings.")

    @classmethod
    def from_user(cls, user: User) -> Self:
        """Build response DTO from ORM user."""
        return cls(
            id=str(user.id),
            first_name=user.first_name,
            last_name=user.last_name,
            email=user.email,
            phone_number=user.phone_number,
            phone=user.phone_number,
            bio=user.bio,
            role=user.role,
            name=f"{user.first_name} {user.last_name}".strip(),
        )


class ProfileUpdateSuccessResponse(ApiSuccessResponse[ProfileData]):
    """200 response for profile update."""


class PasswordChangeSuccessResponse(ApiSuccessResponse[TokenPairData]):
    """200 response for password change.

    Changing the password revokes every previously issued token; ``data`` carries a fresh
    token pair so the current session can continue.
    """