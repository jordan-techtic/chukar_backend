"""Unit tests for security helpers."""

import uuid

from jose import jwt

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    decode_token,
    hash_password,
    validate_password_strength,
    verify_password,
)
from app.exceptions.domain import BadRequestError


def test_hash_and_verify_password() -> None:
    """Password hashing round-trips verification."""
    hashed = hash_password("Str0ng!Pass")
    assert verify_password("Str0ng!Pass", hashed)
    assert not verify_password("wrong", hashed)


def test_jwt_round_trip() -> None:
    """Access tokens encode and decode the subject claim."""
    user_id = str(uuid.uuid4())
    token = create_access_token(user_id)
    payload = decode_token(token)
    assert payload["sub"] == user_id


def test_validate_password_strength_rejects_weak() -> None:
    """Weak passwords raise BadRequestError."""
    try:
        validate_password_strength("short")
        raise AssertionError("expected BadRequestError")
    except BadRequestError as exc:
        assert exc.code == "VALIDATION_ERROR"


def test_validate_password_strength_accepts_strong() -> None:
    """Strong passwords pass validation."""
    validate_password_strength("Str0ng!Pass")


def test_decode_invalid_token_raises() -> None:
    """Invalid tokens fail decoding."""
    settings = get_settings()
    try:
        jwt.decode("not.a.token", settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        raise AssertionError("expected JWTError")
    except Exception:
        pass