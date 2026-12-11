"""Password hashing and JWT utilities."""

import re
from datetime import UTC, datetime, timedelta
from typing import Any

from jose import jwt
from passlib.context import CryptContext

from app.core.config import Settings, get_settings
from app.exceptions.domain import BadRequestError

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

_PASSWORD_SPECIAL = re.compile(r"[!@#$%^&*(),.?\":{}|<>_\-\[\]\\;/+=~`']")
_PASSWORD_UPPER = re.compile(r"[A-Z]")
_PASSWORD_LOWER = re.compile(r"[a-z]")
_PASSWORD_DIGIT = re.compile(r"\d")


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password for storage."""
    return pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored hash."""
    return pwd_context.verify(plain_password, hashed_password)


def validate_password_strength(password: str) -> None:
    """Enforce password complexity rules from product specification."""
    if len(password) < 8:
        raise BadRequestError(
            message="Password must be at least 8 characters.",
            code="VALIDATION_ERROR",
            fields={"new_password": "Password must be at least 8 characters."},
        )
    if not _PASSWORD_UPPER.search(password):
        raise BadRequestError(
            message="Password must include an uppercase letter.",
            code="VALIDATION_ERROR",
            fields={"new_password": "Password must include an uppercase letter."},
        )
    if not _PASSWORD_LOWER.search(password):
        raise BadRequestError(
            message="Password must include a lowercase letter.",
            code="VALIDATION_ERROR",
            fields={"new_password": "Password must include a lowercase letter."},
        )
    if not _PASSWORD_DIGIT.search(password):
        raise BadRequestError(
            message="Password must include a number.",
            code="VALIDATION_ERROR",
            fields={"new_password": "Password must include a number."},
        )
    if not _PASSWORD_SPECIAL.search(password):
        raise BadRequestError(
            message="Password must include a special character.",
            code="VALIDATION_ERROR",
            fields={"new_password": "Password must include a special character."},
        )


def create_access_token(
    subject: str,
    *,
    settings: Settings | None = None,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT access token with subject claim."""
    config = settings or get_settings()
    expire = datetime.now(UTC) + (
        expires_delta or timedelta(minutes=config.access_token_expire_minutes)
    )
    payload = {"sub": subject, "exp": expire, "type": "access"}
    return jwt.encode(payload, config.jwt_secret, algorithm=config.jwt_algorithm)


def decode_token(token: str, *, settings: Settings | None = None) -> dict[str, Any]:
    """Decode and validate a JWT, raising JWTError on failure."""
    config = settings or get_settings()
    return jwt.decode(token, config.jwt_secret, algorithms=[config.jwt_algorithm])