"""JWT utilities and password hashing."""

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import Settings, get_settings
from app.exceptions.domain import UnauthorizedError

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password for storage."""
    return pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Return True when the plaintext password matches the hash."""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(subject: UUID | str, settings: Settings | None = None) -> str:
    """
    Create a signed JWT access token.

    Args:
        subject: Principal identifier (typically user id).
        settings: Optional settings override for testing.
    """
    config = settings or get_settings()
    expire = datetime.now(timezone.utc) + timedelta(minutes=config.access_token_expire_minutes)
    payload = {"sub": str(subject), "exp": expire, "type": "access"}
    return jwt.encode(payload, config.jwt_secret, algorithm=config.jwt_algorithm)


def create_refresh_token(subject: UUID | str, settings: Settings | None = None) -> str:
    """Create a signed JWT refresh token."""
    config = settings or get_settings()
    expire = datetime.now(timezone.utc) + timedelta(days=config.refresh_token_expire_days)
    payload = {"sub": str(subject), "exp": expire, "type": "refresh"}
    return jwt.encode(payload, config.jwt_secret, algorithm=config.jwt_algorithm)


def decode_token(token: str, settings: Settings | None = None) -> dict[str, Any]:
    """
    Decode and validate a JWT.

    Raises:
        UnauthorizedError: When the token is invalid or expired.
    """
    config = settings or get_settings()
    try:
        return jwt.decode(token, config.jwt_secret, algorithms=[config.jwt_algorithm])
    except JWTError as exc:
        raise UnauthorizedError("Invalid or expired access token.") from exc