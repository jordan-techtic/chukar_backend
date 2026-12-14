"""Marketing Team Member my-profile routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.common import ApiErrorResponse
from app.schemas.marketing_team_member_profile import (
    PasswordChangeRequest,
    PasswordChangeSuccessResponse,
    ProfileData,
    ProfileUpdateRequest,
    ProfileUpdateSuccessResponse,
)
from app.services.auth_service import AuthService
from app.services.user_profile_service import UserProfileService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member Profile"],
)

_ERROR_RESPONSES: dict[int, dict] = {
    400: {"model": ApiErrorResponse, "description": "Business validation failed."},
    401: {"model": ApiErrorResponse, "description": "Missing or invalid credentials."},
    409: {"model": ApiErrorResponse, "description": "Conflict (e.g. duplicate email)."},
    422: {"model": ApiErrorResponse, "description": "Request validation failed."},
    500: {"model": ApiErrorResponse, "description": "Unexpected server error."},
}


def get_profile_service(db: Annotated[Session, Depends(get_db)]) -> UserProfileService:
    """Provide a profile service for the request."""
    return UserProfileService(UserRepository(db))


@router.put(
    "/profile",
    response_model=ProfileUpdateSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Update my profile",
    description=(
        "Updates the authenticated user's profile (first name, last name, email, "
        "phone number, bio). Emails are stored lowercase. Changing the email requires "
        "`current_password` (400 `CURRENT_PASSWORD_REQUIRED` / `INVALID_CURRENT_PASSWORD`); "
        "a duplicate email returns 409. Figma fields `unrecognized_field` and "
        "`unrecognized_fields` are accepted and ignored."
    ),
    responses=_ERROR_RESPONSES,
)
def update_profile(
    body: ProfileUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[UserProfileService, Depends(get_profile_service)],
) -> ProfileUpdateSuccessResponse:
    """Update the current user's profile information."""
    updated = service.update_profile(current_user, body)
    return ProfileUpdateSuccessResponse(
        message="Profile updated successfully.",
        data=ProfileData.from_user(updated),
    )


@router.patch(
    "/profile/password",
    response_model=PasswordChangeSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Change my password",
    description=(
        "Changes the authenticated user's password. Requires the current password "
        "(wrong value: 400 `INVALID_CURRENT_PASSWORD`), a strong new password (max 72 "
        "bytes), and a matching confirmation. All previously issued tokens are revoked; "
        "`data` contains a fresh access/refresh token pair."
    ),
    responses={
        400: _ERROR_RESPONSES[400],
        401: _ERROR_RESPONSES[401],  # missing/invalid token only
        422: _ERROR_RESPONSES[422],
        500: _ERROR_RESPONSES[500],
    },
)
def change_password(
    body: PasswordChangeRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[UserProfileService, Depends(get_profile_service)],
    db: Annotated[Session, Depends(get_db)],
) -> PasswordChangeSuccessResponse:
    """Change the current user's password and return a fresh token pair."""
    updated = service.change_password(current_user, body)
    return PasswordChangeSuccessResponse(
        message="Password changed successfully.",
        data=AuthService(UserRepository(db)).issue_tokens(updated),
    )