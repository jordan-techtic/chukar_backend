"""Authentication-related schemas."""

import uuid
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import password_max_bytes
from app.schemas.common import ApiSuccessResponse


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    """Lightweight principal decoded from a local JWT."""

    user_id: uuid.UUID
    token_type: str = "access"
    role: str | None = None
    token_version: int = 0


class LoginRequest(BaseModel):
    """POST /auth/login body."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"email": "amy@calendarflow.io", "password": "Str0ng!Pass"}]
        }
    )

    email: EmailStr = Field(..., description="Account email (case-insensitive).")
    password: str = Field(..., min_length=1, description="Account password (max 72 bytes).")

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        """Emails are compared lowercase."""
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("password")
    @classmethod
    def password_limit(cls, value: str) -> str:
        """bcrypt limit."""
        return password_max_bytes(value)


class RefreshRequest(BaseModel):
    """POST /auth/refresh body."""

    refresh_token: str = Field(..., min_length=1, description="Refresh token from login.")


class AcceptInviteRequest(BaseModel):
    """POST /auth/accept-invite body."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "token": "<token from the invite link>",
                    "password": "Str0ng!Pass",
                    "confirm_password": "Str0ng!Pass",
                }
            ]
        }
    )

    token: str = Field(
        ..., min_length=1, max_length=512, description="Invite token from the email link."
    )
    password: str = Field(
        ...,
        min_length=1,
        description="New password: 8+ chars, upper, lower, digit, special; max 72 bytes.",
    )
    confirm_password: str = Field(..., min_length=1, description="Must match password.")

    @field_validator("password", "confirm_password")
    @classmethod
    def password_limit(cls, value: str) -> str:
        """bcrypt limit."""
        return password_max_bytes(value)


class TokenPairData(BaseModel):
    """Issued JWTs."""

    access_token: str = Field(..., description="Bearer access token (type=access).")
    refresh_token: str = Field(
        ..., description="Refresh token (type=refresh); use with /auth/refresh."
    )
    token_type: str = Field(default="bearer")
    expires_in: int = Field(..., description="Access token lifetime in seconds.")


class TokenPairSuccessResponse(ApiSuccessResponse[TokenPairData]):
    """200 response with a token pair."""
