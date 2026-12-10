"""Marketing team user management."""

from __future__ import annotations

import secrets

from sqlalchemy.orm import Session

from app.clients.sendgrid_client import SendGridClient
from app.core.manage_user_roles import display_role_from_user, to_application_role
from app.core.security import hash_password
from app.exceptions.domain import ConflictError
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.marketing_user import (
    ManagedUserListData,
    ManagedUserResponse,
    UserInviteRequest,
)
from app.schemas.pagination import PaginationParams, build_pagination_meta
from app.utils.datetime_parse import format_iso8601_z


def _display_name(user: User) -> str:
    first = (user.first_name or "").strip()
    last = (user.last_name or "").strip()
    if first and last:
        return f"{first} {last}"
    if first:
        return first
    local = user.email.split("@", maxsplit=1)[0]
    return local.replace(".", " ").title()


class MarketingUserService:
    """List and invite users for manage-users screen."""

    def __init__(
        self,
        repository: UserRepository,
        *,
        sendgrid_client: SendGridClient | None = None,
    ) -> None:
        self._repository = repository
        self._sendgrid = sendgrid_client or SendGridClient()

    @classmethod
    def from_session(cls, db: Session) -> MarketingUserService:
        return cls(UserRepository(db))

    def _to_response(self, user: User) -> ManagedUserResponse:
        display_role = display_role_from_user(team_role=user.team_role, application_role=user.role)
        status = "active" if user.is_active else "inactive"
        last_active_dt = user.last_active_at or user.updated_at
        last_active = format_iso8601_z(last_active_dt) if last_active_dt else None
        name = _display_name(user)
        return ManagedUserResponse(
            id=user.id,
            email=user.email,
            role=display_role,
            roles=[display_role],
            name=name,
            status=status,
            last_active=last_active,
            title=name,
        )

    def list_users(
        self,
        *,
        search: str | None,
        pagination: PaginationParams,
    ) -> ManagedUserListData:
        rows, total = self._repository.list_paginated(
            search=search,
            offset=pagination.offset,
            limit=pagination.limit,
        )
        meta = build_pagination_meta(total, pagination)
        return ManagedUserListData.build([self._to_response(row) for row in rows], meta)

    def invite_user(self, payload: UserInviteRequest) -> ManagedUserResponse:
        email = str(payload.email)
        if self._repository.exists_by_email(email):
            raise ConflictError(
                "A user with this email already exists.",
                code="EMAIL_ALREADY_EXISTS",
            )

        temp_password = secrets.token_urlsafe(24)
        entity = User(
            email=email,
            username=email,
            hashed_password=hash_password(temp_password),
            role=to_application_role(payload.role),
            team_role=payload.role,
            is_active=True,
            last_active_at=None,
        )
        saved = self._repository.add(entity)

        self._sendgrid.send_event_notification(
            to_email=email,
            subject="You have been invited to the Marketing Calendar",
            html_content=(
                "<p>You have been invited to join the marketing team workspace.</p>"
                "<p>Check your administrator for login instructions.</p>"
            ),
        )

        return self._to_response(saved)