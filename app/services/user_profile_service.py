"""Business logic for marketing team member profile management."""

from app.core.security import hash_password, verify_password
from app.exceptions.domain import BadRequestError, ConflictError, UnauthorizedError
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.marketing_team_member_profile import (
    PasswordChangeRequest,
    ProfileResponseData,
    ProfileUpdateRequest,
)


class UserProfileService:
    """Update profile fields and passwords for the authenticated user."""

    def __init__(self, repository: UserRepository) -> None:
        self._repository = repository

    @staticmethod
    def _to_profile_data(user: User) -> ProfileResponseData:
        """Map a user entity to an API profile response."""
        return ProfileResponseData(
            id=str(user.id),
            first_name=user.first_name or "",
            last_name=user.last_name or "",
            email=user.email,
            phone_number=user.phone_number,
            bio=user.bio,
            role=user.role,
        )

    def update_profile(self, user: User, payload: ProfileUpdateRequest) -> ProfileResponseData:
        """
        Update profile fields for the given user.

        Raises:
            ConflictError: When email is used by another account.
        """
        normalized_email = payload.email.lower()
        if self._repository.email_exists_for_other_user(normalized_email, user.id):
            raise ConflictError(
                message="The email provided is already in use by another account.",
                code="EMAIL_ALREADY_EXISTS",
            )
        user.first_name = payload.first_name
        user.last_name = payload.last_name
        user.email = normalized_email
        user.phone_number = payload.phone_number
        user.bio = payload.bio
        saved = self._repository.save(user)
        return self._to_profile_data(saved)

    def change_password(self, user: User, payload: PasswordChangeRequest) -> None:
        """
        Change the user's password after validating current credentials.

        Raises:
            BadRequestError: When confirm_password does not match new_password.
            UnauthorizedError: When current_password is incorrect.
        """
        if payload.new_password != payload.confirm_password:
            raise BadRequestError(
                message="New password and confirm password do not match.",
                code="PASSWORD_MISMATCH",
                details={"field": "confirm_password"},
            )
        if not verify_password(payload.current_password, user.hashed_password):
            raise UnauthorizedError("Current password is incorrect.")
        user.hashed_password = hash_password(payload.new_password)
        self._repository.save(user)