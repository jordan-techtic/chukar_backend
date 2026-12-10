"""Display roles for manage-users screen."""

from __future__ import annotations

from typing import Literal

from app.models.user import UserRole

ManageUserRoleLiteral = Literal["Admin", "User"]

ALLOWED_MANAGE_USER_ROLES: frozenset[str] = frozenset({"Admin", "User"})


def to_application_role(manage_role: str) -> UserRole:
    """Map UI manage role to internal JWT role."""
    if manage_role == "Admin":
        return UserRole.marketing_team_member
    return UserRole.viewer


def display_role_from_user(*, team_role: str | None, application_role: UserRole) -> str:
    """Resolve display role for API responses."""
    if team_role in ALLOWED_MANAGE_USER_ROLES:
        return team_role
    if application_role == UserRole.marketing_team_member:
        return "Admin"
    return "User"