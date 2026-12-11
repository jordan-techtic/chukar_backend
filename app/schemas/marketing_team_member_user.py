"""Manage-users API schemas."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.user import User
from app.schemas.common import ApiSuccessResponse
from app.schemas.frontend_compat import FrontendUiFields
from app.schemas.pagination import PageMeta
from app.utils.datetime_parse import format_iso_datetime

MANAGEMENT_ROLES: frozenset[str] = frozenset({"Admin", "User"})


class UserInviteRequest(BaseModel):
    """POST /marketing-team-member/users body."""

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "examples": [
                {
                    "email": "john.doe@company.com",
                    "role": "Admin",
                }
            ]
        },
    )

    email: EmailStr = Field(
        ...,
        description="Email address for the invited user.",
        examples=["john.doe@company.com"],
    )
    role: Literal["Admin", "User"] = Field(
        ...,
        description="Management role assigned to the user.",
        examples=["Admin"],
    )

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        """Normalize email input."""
        if isinstance(value, str):
            return value.strip().lower()
        return value


class ManagedUserData(FrontendUiFields):
    """User row for manage-users table."""

    id: str = Field(..., description="User UUID.")
    email: str = Field(..., description="User email address.")
    name: str = Field(..., description="Display name for the user list.")
    title: str = Field(..., description="Alias for display name in table title column.")
    role: str = Field(..., description="Management role (Admin or User).", examples=["Admin"])
    roles: list[str] = Field(
        ...,
        description="Roles array for UI bindings.",
        examples=[["Admin"]],
    )
    status: Literal["active", "inactive"] = Field(
        ...,
        description="Account status.",
        examples=["active"],
    )
    last_active: str | None = Field(
        default=None,
        description="Last activity timestamp (ISO 8601 UTC).",
        examples=["2023-10-01T12:00:00Z"],
    )

    @classmethod
    def from_user(cls, user: User) -> Self:
        """Map ORM user to manage-users DTO."""
        display_name = f"{user.first_name} {user.last_name}".strip()
        management_role = user.management_role if user.management_role in MANAGEMENT_ROLES else "User"
        return cls(
            id=str(user.id),
            email=user.email,
            name=display_name,
            title=display_name,
            role=management_role,
            roles=[management_role],
            status="active" if user.is_active else "inactive",
            last_active=format_iso_datetime(user.updated_at),
        )


class ManagedUserListData(BaseModel):
    """Paginated user list."""

    users: list[ManagedUserData] = Field(..., description="Users for the current page.")
    items: list[ManagedUserData] = Field(
        ...,
        description="Alias of users for standard pagination clients.",
    )
    total_count: int = Field(..., description="Total users matching the query.")
    page: int
    limit: int
    total: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def from_page(
        cls,
        users: list[User],
        *,
        total: int,
        page: int,
        limit: int,
    ) -> Self:
        """Build list response with pagination metadata."""
        mapped = [ManagedUserData.from_user(item) for item in users]
        meta = PageMeta.from_total(total=total, page=page, limit=limit)
        return cls(
            users=mapped,
            items=mapped,
            total_count=total,
            page=meta.page,
            limit=meta.limit,
            total=meta.total,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_previous=meta.has_previous,
        )


class UserInviteSuccessResponse(ApiSuccessResponse[ManagedUserData]):
    """201 response for user invitation."""


class ManagedUserListSuccessResponse(ApiSuccessResponse[ManagedUserListData]):
    """200 response for user list."""