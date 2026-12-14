"""User profile update and password change use cases."""

from app.core.security import hash_password, validate_password_strength, verify_password
from app.exceptions.domain import BadRequestError, ConflictError
from app.models.user import User
from app.repositories.user_repository import UserRepository, normalize_email
from app.schemas.marketing_team_member_profile import (
    PasswordChangeRequest,
    ProfileUpdateRequest,
)


def _invalid_current_password() -> BadRequestError:
    # 400, not 401: the bearer token is valid; 401 would make clients drop the session.
    return BadRequestError(
        "Current password is incorrect.",
        code="INVALID_CURRENT_PASSWORD",
        fields={"current_password": "Current password is incorrect."},
    )


class UserProfileService:
    """Business logic for my-profile operations."""

    def __init__(self, user_repository: UserRepository) -> None:
        self._users = user_repository

    def update_profile(self, user: User, payload: ProfileUpdateRequest) -> User:
        """Update the authenticated user's profile fields.

        Changing the email requires ``current_password``. Does not touch last-active.
        """
        new_email = normalize_email(str(payload.email))
        if new_email != normalize_email(user.email):
            if not payload.current_password:
                raise BadRequestError(
                    "Current password is required to change your email.",
                    code="CURRENT_PASSWORD_REQUIRED",
                    fields={"current_password": "Required when changing email."},
                )
            if not verify_password(payload.current_password, user.hashed_password):
                raise _invalid_current_password()
            if self._users.email_taken_by_other(user.id, new_email):
                raise ConflictError(
                    "Email is already in use by another account.",
                    code="EMAIL_ALREADY_EXISTS",
                )

        user.first_name = payload.first_name
        user.last_name = payload.last_name
        user.email = new_email
        user.phone_number = payload.phone_number
        user.bio = payload.bio
        return self._users.save(user)

    def change_password(self, user: User, payload: PasswordChangeRequest) -> User:
        """Change password after validating current credentials and strength.

        Bumps ``token_version`` so every previously issued token stops working.
        """
        if payload.new_password != payload.confirm_password:
            raise BadRequestError(
                "New password and confirm password do not match.",
                code="PASSWORD_MISMATCH",
                fields={"confirm_password": "Passwords do not match."},
            )

        validate_password_strength(payload.new_password)

        if not verify_password(payload.current_password, user.hashed_password):
            raise _invalid_current_password()

        user.hashed_password = hash_password(payload.new_password)
        user.token_version = (user.token_version or 0) + 1
        return self._users.save(user)
