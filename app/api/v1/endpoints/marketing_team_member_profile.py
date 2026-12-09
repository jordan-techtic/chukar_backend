"""Marketing team member profile routes."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.marketing_team_member_profile import (
    PasswordChangeRequest,
    ProfileMessageSuccessResponse,
    ProfileUpdateRequest,
    ProfileUpdateSuccessResponse,
)
from app.core.openapi import COMMON_ERROR_RESPONSES
from app.services.user_profile_service import UserProfileService

router = APIRouter(prefix="/marketing-team-member", tags=["Marketing Team Member — Profile"])


def get_profile_service(db: Annotated[Session, Depends(get_db)]) -> UserProfileService:
    """Provide a profile service bound to the request database session."""
    return UserProfileService(UserRepository(db))


@router.put(
    "/profile",
    response_model=ProfileUpdateSuccessResponse,
    operation_id="updateMarketingTeamMemberProfile",
    summary="Update marketing team member profile",
    description=(
        "Updates the authenticated user's profile (`first_name`, `last_name`, `email`, "
        "optional `phone_number`, optional `bio`). Figma fields `unrecognized_field` and "
        "`unrecognized_fields` are accepted and ignored. Requires Bearer JWT."
    ),
    responses={
        200: {"description": "Profile updated successfully."},
        401: COMMON_ERROR_RESPONSES[401],
        409: COMMON_ERROR_RESPONSES[409],
        422: COMMON_ERROR_RESPONSES[422],
        500: COMMON_ERROR_RESPONSES[500],
    },
)
def update_profile(
    body: ProfileUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[UserProfileService, Depends(get_profile_service)],
) -> ProfileUpdateSuccessResponse:
    """Update profile information for the authenticated user."""
    profile = service.update_profile(current_user, body)
    return ProfileUpdateSuccessResponse(
        message="Profile updated successfully.",
        data=profile,
    )


@router.patch(
    "/profile/password",
    response_model=ProfileMessageSuccessResponse,
    operation_id="changeMarketingTeamMemberPassword",
    summary="Change marketing team member password",
    description=(
        "Changes the authenticated user's password (`current_password`, `new_password`, "
        "`confirm_password`). New password must be at least 8 characters and include "
        "uppercase, lowercase, digit, and special character."
    ),
    responses={
        200: {"description": "Password changed successfully."},
        400: COMMON_ERROR_RESPONSES[400],
        401: COMMON_ERROR_RESPONSES[401],
        422: COMMON_ERROR_RESPONSES[422],
        500: COMMON_ERROR_RESPONSES[500],
    },
)
def change_password(
    body: PasswordChangeRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[UserProfileService, Depends(get_profile_service)],
) -> ProfileMessageSuccessResponse:
    """Change password for the authenticated user."""
    service.change_password(current_user, body)
    return ProfileMessageSuccessResponse(
        message="Password changed successfully.",
        data={},
    )