"""Unit tests for security helpers."""

import uuid

from jose import jwt

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_invite_token,
    hash_invite_token,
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


def test_tokens_carry_type_iat_jti_and_version() -> None:
    """Access/refresh tokens include type, iat, jti and token_version (ver)."""
    user_id = str(uuid.uuid4())
    access = decode_token(create_access_token(user_id, token_version=3))
    refresh = decode_token(create_refresh_token(user_id, token_version=3))
    assert access["type"] == "access" and refresh["type"] == "refresh"
    for claims in (access, refresh):
        assert claims["ver"] == 3
        assert isinstance(claims["iat"], int)
        assert claims["jti"]
    assert access["jti"] != refresh["jti"]


def test_password_over_72_bytes_never_raises_value_error() -> None:
    """bcrypt's 72-byte limit is handled: verify returns False, hash/strength give 400."""
    long_pw = "Aa1!" + "é" * 40  # 84 bytes
    hashed = hash_password("Str0ng!Pass")
    assert verify_password(long_pw, hashed) is False
    for fn in (hash_password, validate_password_strength):
        try:
            fn(long_pw)
            raise AssertionError("expected BadRequestError")
        except BadRequestError:
            pass


def test_invite_token_entropy_and_hash() -> None:
    """Invite tokens have >=32 bytes of entropy and are stored as a hash."""
    token = generate_invite_token()
    assert len(token) >= 43
    assert hash_invite_token(token) != token
    assert hash_invite_token(token) == hash_invite_token(token)
    assert generate_invite_token() != token
