"""Marketing team member profile request and response schemas."""

import re

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.common import ApiSuccessResponse

_PHONE_PATTERN = re.compile(r"^\+?[\d\s().\-]{7,32}$")
_PASSWORD_SPECIAL = re.compile(r"[^A-Za-z0-9]")


class ProfileUpdateRequest(BaseModel):
    """Payload for updating the authenticated user's profile."""

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "example": {
                "first_name": "Amy",
                "last_name": "Morse",
                "email": "amy.morse@calendarflow.io",
                "phone_number": "+01 54545 45454",
                "bio": "Tell us about yourself...",
                "unrecognized_field": "string",
                "unrecognized_fields": "string",
            }
        },
    )

    first_name: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="User's first name.",
        examples=["Amy"],
    )
    last_name: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="User's last name.",
        examples=["Morse"],
    )
    email: EmailStr = Field(..., description="User's email address.", examples=["amy.morse@calendarflow.io"])
    phone_number: str | None = Field(
        default=None,
        description="Optional contact phone number.",
        examples=["+01 54545 45454"],
    )
    bio: str | None = Field(
        default=None,
        max_length=500,
        description="Optional short biography.",
        examples=["Tell us about yourself..."],
    )

    @field_validator("phone_number")
    @classmethod
    def validate_phone_number(cls, value: str | None) -> str | None:
        """Validate phone format when provided."""
        if value is None or not value.strip():
            return None
        if not _PHONE_PATTERN.match(value.strip()):
            raise ValueError("Phone number format is invalid.")
        return value.strip()


class PasswordChangeRequest(BaseModel):
    """Payload for changing the authenticated user's password."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "current_password": "Str0ng!Pass",
                "new_password": "NewStr0ng!Pass1",
                "confirm_password": "NewStr0ng!Pass1",
            }
        },
    )

    current_password: str = Field(..., min_length=1, description="Existing account password.")
    new_password: str = Field(
        ...,
        min_length=8,
        description="New password (min 8 chars, upper, lower, digit, special).",
    )
    confirm_password: str = Field(..., min_length=8, description="Must match new_password.")

    @field_validator("new_password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        """Enforce password complexity rules."""
        if not re.search(r"[A-Z]", value):
            raise ValueError("Password must include an uppercase letter.")
        if not re.search(r"[a-z]", value):
            raise ValueError("Password must include a lowercase letter.")
        if not re.search(r"\d", value):
            raise ValueError("Password must include a number.")
        if not _PASSWORD_SPECIAL.search(value):
            raise ValueError("Password must include a special character.")
        return value


class ProfileResponseData(BaseModel):
    """Profile fields returned after a successful update."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "first_name": "Amy",
                "last_name": "Morse",
                "email": "amy.morse@calendarflow.io",
                "phone_number": "+01 54545 45454",
                "bio": "Tell us about yourself...",
                "role": "marketing_team_member",
            }
        }
    )

    id: str = Field(..., description="User identifier.")
    first_name: str = Field(..., description="User's first name.")
    last_name: str = Field(..., description="User's last name.")
    email: EmailStr = Field(..., description="User's email address.")
    phone_number: str | None = Field(default=None, description="Contact phone number.")
    bio: str | None = Field(default=None, description="User biography.")
    role: str = Field(..., description="Assigned application role.")


class ProfileUpdateSuccessResponse(ApiSuccessResponse[ProfileResponseData]):
    """Success envelope for profile update."""


class ProfileMessageSuccessResponse(ApiSuccessResponse[dict]):
    """Success envelope with message only (password change)."""