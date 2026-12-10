"""Manage-users API schemas."""

from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.manage_user_roles import ALLOWED_MANAGE_USER_ROLES
from app.schemas.pagination import PaginationMeta


class UserInviteRequest(BaseModel):
    """Invite a new team user."""

    model_config = {
        "json_schema_extra": {
            "example": {
                "email": "john.doe@company.com",
                "role": "Admin",
            }
        }
    }

    email: EmailStr = Field(..., description="Invitee email address.")
    role: Literal["Admin", "User"] = Field(..., description="Team role label.")

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().lower()
        return value


class ManagedUserResponse(BaseModel):
    """User row for manage-users table."""

    id: uuid.UUID
    email: str
    role: str = Field(description="Display role: Admin or User.")
    roles: list[str] = Field(description="Role labels for UI chips.")
    name: str = Field(description="Display name.")
    status: str = Field(description="active or inactive.")
    last_active: str | None = Field(default=None, description="ISO 8601 last active timestamp.")
    title: str | None = Field(default=None, description="Display title alias.")
    description: str | None = None
    link: str | None = None
    address: str | None = None


class ManagedUserListData(BaseModel):
    users: list[ManagedUserResponse]
    items: list[ManagedUserResponse]
    total: int
    total_count: int
    page: int
    limit: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def build(cls, users: list[ManagedUserResponse], meta: PaginationMeta) -> ManagedUserListData:
        return cls(
            users=users,
            items=users,
            total=meta.total,
            total_count=meta.total_count,
            page=meta.page,
            limit=meta.limit,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_previous=meta.has_previous,
        )


class UserInviteSuccessResponse(BaseModel):
    success: bool = True
    message: str = "User invited successfully."
    data: ManagedUserResponse


class ManagedUserListSuccessResponse(BaseModel):
    success: bool = True
    message: str = "Users retrieved successfully."
    data: ManagedUserListData