"""Local JWT authentication routes: login, refresh, accept-invite (public)."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    AcceptInviteRequest,
    LoginRequest,
    RefreshRequest,
    TokenPairSuccessResponse,
)
from app.schemas.common import ApiErrorResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Auth"])


def get_auth_service(db: Annotated[Session, Depends(get_db)]) -> AuthService:
    """Provide the auth service for the request."""
    return AuthService(UserRepository(db))


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]

_422 = {"model": ApiErrorResponse, "description": "Validation failed (e.g. password > 72 bytes)."}


@router.post(
    "/login",
    response_model=TokenPairSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Log in",
    description=(
        "Exchange email (case-insensitive) and password for an access token "
        "(`type=access`, ACCESS_TOKEN_EXPIRE_MINUTES) and a refresh token (`type=refresh`, "
        "REFRESH_TOKEN_EXPIRE_DAYS). Unknown email, wrong password, inactive and invited "
        "(not yet accepted) accounts all return the same 401 `INVALID_CREDENTIALS`. "
        "Updates the user's last-active timestamp."
    ),
    responses={
        401: {"model": ApiErrorResponse, "description": "`INVALID_CREDENTIALS`."},
        422: _422,
    },
)
def login(body: LoginRequest, service: AuthServiceDep) -> TokenPairSuccessResponse:
    """Password login."""
    tokens = service.login(str(body.email), body.password)
    return TokenPairSuccessResponse(message="Logged in successfully.", data=tokens)


@router.post(
    "/refresh",
    response_model=TokenPairSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Refresh tokens",
    description=(
        "Exchange a refresh token for a new access/refresh pair. Rejected (401 "
        "`INVALID_REFRESH_TOKEN`) if expired, not a refresh token, the user is inactive, or "
        "the user's password changed / account was deactivated since it was issued."
    ),
    responses={401: {"model": ApiErrorResponse, "description": "`INVALID_REFRESH_TOKEN`."}},
)
def refresh(body: RefreshRequest, service: AuthServiceDep) -> TokenPairSuccessResponse:
    """Refresh token exchange."""
    tokens = service.refresh(body.refresh_token)
    return TokenPairSuccessResponse(message="Token refreshed successfully.", data=tokens)


@router.post(
    "/accept-invite",
    response_model=TokenPairSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Accept an invite",
    description=(
        "Sets the invited user's password (8+ chars, upper, lower, digit, special; max 72 "
        "bytes), activates the account, consumes the single-use token and returns a token "
        "pair. Invalid/used/cancelled token: 400 `INVITE_TOKEN_INVALID`; expired: 400 "
        "`INVITE_TOKEN_EXPIRED`; mismatch: 400 `PASSWORD_MISMATCH`; weak: 400 "
        "`VALIDATION_ERROR`."
    ),
    responses={
        400: {"model": ApiErrorResponse, "description": "Invalid/expired token or weak password."},
        422: _422,
    },
)
def accept_invite(body: AcceptInviteRequest, service: AuthServiceDep) -> TokenPairSuccessResponse:
    """Accept invite and activate account."""
    tokens = service.accept_invite(body.token, body.password, body.confirm_password)
    return TokenPairSuccessResponse(message="Invite accepted. Your account is active.", data=tokens)
