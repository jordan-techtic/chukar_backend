"""JWT and password hashing helpers."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import get_settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Return True when the plain password matches the hash."""
    return pwd_context.verify(plain_password, hashed_password)


def hash_password(password: str) -> str:
    """Hash a password for storage."""
    return pwd_context.hash(password)


def create_access_token(subject: str, expires_minutes: int | None = None) -> str:
    """Create a signed JWT access token.

    Args:
        subject: Principal identifier (typically user id).
        expires_minutes: Optional override for token lifetime.

    Returns:
        Encoded JWT string.
    """
    settings = get_settings()
    expire_delta = timedelta(
        minutes=expires_minutes or settings.access_token_expire_minutes,
    )
    expire = datetime.now(UTC) + expire_delta
    payload: dict[str, Any] = {"sub": subject, "exp": expire}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])


def get_token_subject(token: str) -> str:
    """Return the subject claim or raise JWTError."""
    payload = decode_token(token)
    subject = payload.get("sub")
    if not subject or not isinstance(subject, str):
        raise JWTError("Invalid access token subject")
    return subject