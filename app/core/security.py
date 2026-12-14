"""Password hashing, JWT and invite-token utilities."""

import hashlib
import re
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any, Literal

from jose import jwt
from passlib.context import CryptContext

from app.core.config import Settings, get_settings
from app.exceptions.domain import BadRequestError

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# bcrypt only looks at the first 72 bytes and the bcrypt>=4.1 backend raises ValueError
# beyond that; request schemas reject longer passwords with 422 (see password_max_bytes).
PASSWORD_MAX_BYTES = 72
INVITE_TOKEN_BYTES = 32

ACCESS_TOKEN_TYPE = "access"
REFRESH_TOKEN_TYPE = "refresh"
TokenType = Literal["access", "refresh"]

_PASSWORD_SPECIAL = re.compile(r"[!@#$%^&*(),.?\":{}|<>_\-\[\]\\;/+=~`']")
_PASSWORD_UPPER = re.compile(r"[A-Z]")
_PASSWORD_LOWER = re.compile(r"[a-z]")
_PASSWORD_DIGIT = re.compile(r"\d")


def password_too_long(password: str) -> bool:
    """Return True when the UTF-8 encoded password exceeds bcrypt's 72-byte limit."""
    return len(password.encode("utf-8")) > PASSWORD_MAX_BYTES


def password_max_bytes(value: str) -> str:
    """Pydantic validator helper: reject passwords bcrypt cannot hash (422)."""
    if isinstance(value, str) and password_too_long(value):
        raise ValueError(f"Password must be at most {PASSWORD_MAX_BYTES} bytes.")
    return value


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password for storage."""
    if password_too_long(plain_password):
        raise BadRequestError(
            f"Password must be at most {PASSWORD_MAX_BYTES} bytes.",
            code="VALIDATION_ERROR",
            fields={"password": f"Password must be at most {PASSWORD_MAX_BYTES} bytes."},
        )
    return pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored hash (never raises on bad input)."""
    if password_too_long(plain_password):
        return False
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except (ValueError, TypeError):
        return False


@lru_cache(maxsize=1)
def _dummy_password_hash() -> str:
    return pwd_context.hash(secrets.token_urlsafe(16))


def verify_password_dummy() -> None:
    """Burn one bcrypt verification so unknown-user logins take as long as real ones."""
    pwd_context.verify("not-the-password", _dummy_password_hash())


def validate_password_strength(password: str, *, field: str = "new_password") -> None:
    """Enforce password complexity rules from product specification."""
    rules: list[tuple[bool, str]] = [
        (len(password) >= 8, "Password must be at least 8 characters."),
        (not password_too_long(password), f"Password must be at most {PASSWORD_MAX_BYTES} bytes."),
        (bool(_PASSWORD_UPPER.search(password)), "Password must include an uppercase letter."),
        (bool(_PASSWORD_LOWER.search(password)), "Password must include a lowercase letter."),
        (bool(_PASSWORD_DIGIT.search(password)), "Password must include a number."),
        (bool(_PASSWORD_SPECIAL.search(password)), "Password must include a special character."),
    ]
    for ok, message in rules:
        if not ok:
            raise BadRequestError(
                message=message,
                code="VALIDATION_ERROR",
                fields={field: message},
            )


def _create_token(
    subject: str,
    *,
    token_type: TokenType,
    token_version: int,
    lifetime: timedelta,
    config: Settings,
) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": subject,
        "type": token_type,
        "ver": int(token_version),
        "iat": int(now.timestamp()),
        "exp": now + lifetime,
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, config.jwt_secret, algorithm=config.jwt_algorithm)


def create_access_token(
    subject: str,
    *,
    settings: Settings | None = None,
    expires_delta: timedelta | None = None,
    token_version: int = 0,
) -> str:
    """Create a signed access JWT (claims: sub, type=access, ver, iat, exp, jti)."""
    config = settings or get_settings()
    return _create_token(
        subject,
        token_type=ACCESS_TOKEN_TYPE,
        token_version=token_version,
        lifetime=expires_delta or timedelta(minutes=config.access_token_expire_minutes),
        config=config,
    )


def create_refresh_token(
    subject: str,
    *,
    settings: Settings | None = None,
    expires_delta: timedelta | None = None,
    token_version: int = 0,
) -> str:
    """Create a signed refresh JWT (claims: sub, type=refresh, ver, iat, exp, jti)."""
    config = settings or get_settings()
    return _create_token(
        subject,
        token_type=REFRESH_TOKEN_TYPE,
        token_version=token_version,
        lifetime=expires_delta or timedelta(days=config.refresh_token_expire_days),
        config=config,
    )


def decode_token(token: str, *, settings: Settings | None = None) -> dict[str, Any]:
    """Decode and validate a JWT signature/expiry, raising JWTError on failure."""
    config = settings or get_settings()
    return jwt.decode(token, config.jwt_secret, algorithms=[config.jwt_algorithm])


def generate_invite_token() -> str:
    """Return a new random invite token (32 bytes of entropy, URL-safe)."""
    return secrets.token_urlsafe(INVITE_TOKEN_BYTES)


def hash_invite_token(token: str) -> str:
    """Hash an invite token for storage/lookup (SHA-256 hex; tokens are high-entropy)."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
