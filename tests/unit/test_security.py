"""Unit tests for security helpers."""

import uuid

from app.core.config import Settings
from app.core.security import (
    create_access_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.exceptions.domain import UnauthorizedError


def test_password_hash_roundtrip() -> None:
    """Password hashing and verification succeed."""
    hashed = hash_password("Str0ng!Pass")
    assert verify_password("Str0ng!Pass", hashed) is True
    assert verify_password("wrong", hashed) is False


def test_jwt_roundtrip() -> None:
    """Access tokens encode and decode the subject."""
    settings = Settings(jwt_secret="test-secret-key-32chars-minimum!!")
    user_id = uuid.uuid4()
    token = create_access_token(user_id, settings=settings)
    payload = decode_token(token, settings=settings)
    assert payload["sub"] == str(user_id)


def test_decode_invalid_token_raises_unauthorized() -> None:
    """Invalid tokens raise UnauthorizedError."""
    settings = Settings(jwt_secret="test-secret-key-32chars-minimum!!")
    try:
        decode_token("not-a-jwt", settings=settings)
        raised = False
    except UnauthorizedError:
        raised = True
    assert raised is True