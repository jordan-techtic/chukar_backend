"""User profile update and password change use cases."""

from app.core.security import hash_password, validate_password_strength, verify_password
from app.exceptions.domain import BadRequestError, ConflictError, UnauthorizedError
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.marketing_team_member_profile import (
    PasswordChangeRequest,
    ProfileUpdateRequest,
)


class UserProfileService:
    """Business logic for my-profile operations."""

    def __init__(self, user_repository: UserRepository) -> None:
        self._users = user_repository

    def update_profile(self, user: User, payload: ProfileUpdateRequest) -> User:
        """Update the authenticated user's profile fields."""
        if self._users.email_taken_by_other(user.id, payload.email):
            raise ConflictError(
                "Email is already in use by another account.",
                code="EMAIL_ALREADY_EXISTS",
            )

        user.first_name = payload.first_name
        user.last_name = payload.last_name
        user.email = payload.email
        user.phone_number = payload.phone_number
        user.bio = payload.bio
        return self._users.save(user)

    def change_password(self, user: User, payload: PasswordChangeRequest) -> None:
        """Change password after validating current credentials and strength."""
        if payload.new_password != payload.confirm_password:
            raise BadRequestError(
                "New password and confirm password do not match.",
                code="PASSWORD_MISMATCH",
                fields={"confirm_password": "Passwords do not match."},
            )

        validate_password_strength(payload.new_password)

        if not verify_password(payload.current_password, user.hashed_password):
            raise UnauthorizedError(
                "Current password is incorrect.",
                code="INVALID_CURRENT_PASSWORD",
            )

        user.hashed_password = hash_password(payload.new_password)
        self._users.save(user)