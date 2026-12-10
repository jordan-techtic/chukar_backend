"""Marketing activity business logic."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.clients.sendgrid_client import SendGridClient
from app.exceptions.domain import BadRequestError, ConflictError, NotFoundError
from app.models.marketing_activity import MarketingActivity
from app.repositories.marketing_activity_repository import (
    ALLOWED_SORT_COLUMNS,
    MarketingActivityRepository,
)
from app.schemas.marketing_activity import (
    MarketingActivityCreateRequest,
    MarketingActivityListData,
    MarketingActivityResponse,
    MarketingActivityUpdateRequest,
)
from app.schemas.pagination import PaginationParams, build_pagination_meta
from app.utils.datetime_parse import format_iso8601_z


class MarketingActivityService:
    """CRUD for manage-activity marketing activities."""

    def __init__(
        self,
        repository: MarketingActivityRepository,
        *,
        sendgrid_client: SendGridClient | None = None,
    ) -> None:
        self._repository = repository
        self._sendgrid = sendgrid_client or SendGridClient()

    @classmethod
    def from_session(cls, db: Session) -> MarketingActivityService:
        return cls(MarketingActivityRepository(db))

    def _to_response(self, activity: MarketingActivity) -> MarketingActivityResponse:
        status = "active" if activity.is_active else "inactive"
        created = format_iso8601_z(activity.created_at)
        return MarketingActivityResponse(
            id=activity.id,
            activity_name=activity.activity_name,
            activity_type=activity.activity_type,
            notes=activity.notes,
            campaign_code=activity.campaign_code,
            status=status,
            created_date=created,
            name=activity.activity_name,
            title=activity.activity_name,
            description=activity.notes,
            email=activity.notification_email,
            link=None,
            address=None,
        )

    def list_activities(
        self,
        *,
        search: str | None,
        sort: str,
        pagination: PaginationParams,
    ) -> MarketingActivityListData:
        sort_key = sort.lstrip("-")
        if sort_key not in ALLOWED_SORT_COLUMNS:
            raise BadRequestError(
                f"Invalid sort field. Allowed: {', '.join(sorted(ALLOWED_SORT_COLUMNS))}",
                code="INVALID_SORT_FIELD",
            )
        rows, total = self._repository.list_paginated(
            search=search,
            sort=sort,
            offset=pagination.offset,
            limit=pagination.limit,
        )
        meta = build_pagination_meta(total, pagination)
        return MarketingActivityListData.build([self._to_response(row) for row in rows], meta)

    def get(self, activity_id: uuid.UUID) -> MarketingActivityResponse:
        activity = self._repository.get_active_by_id(activity_id)
        if activity is None:
            raise NotFoundError("Activity not found.")
        return self._to_response(activity)

    def create(self, payload: MarketingActivityCreateRequest) -> MarketingActivityResponse:
        if payload.activity_type == "Email send" and payload.email is None:
            raise BadRequestError(
                "Email is required when activity type is Email send.",
                code="EMAIL_REQUIRED",
            )
        if self._repository.exists_active_by_name(payload.activity_name):
            raise ConflictError(
                "An activity with this name already exists.",
                code="ACTIVITY_NAME_ALREADY_EXISTS",
            )
        if payload.campaign_code and self._repository.exists_by_campaign_code(payload.campaign_code):
            raise ConflictError(
                "An activity with this campaign code already exists.",
                code="CAMPAIGN_CODE_ALREADY_EXISTS",
            )

        entity = MarketingActivity(
            activity_name=payload.activity_name,
            activity_type=payload.activity_type,
            notes=payload.notes,
            notification_email=str(payload.email) if payload.email else None,
            campaign_code=payload.campaign_code,
            is_active=True,
        )
        saved = self._repository.create(entity)

        if saved.activity_type == "Email send" and saved.notification_email:
            self._sendgrid.send_event_notification(
                to_email=saved.notification_email,
                subject=f"Activity scheduled: {saved.activity_name}",
                html_content=f"<p>Marketing activity <strong>{saved.activity_name}</strong> was created.</p>",
            )

        return self._to_response(saved)

    def update(
        self,
        activity_id: uuid.UUID,
        payload: MarketingActivityUpdateRequest,
    ) -> MarketingActivityResponse:
        activity = self._repository.get_active_by_id(activity_id)
        if activity is None:
            raise NotFoundError("Activity not found.")

        if payload.activity_type == "Email send" and payload.email is None and not activity.notification_email:
            raise BadRequestError(
                "Email is required when activity type is Email send.",
                code="EMAIL_REQUIRED",
            )

        if self._repository.exists_active_by_name(payload.activity_name, exclude_id=activity.id):
            raise ConflictError(
                "An activity with this name already exists.",
                code="ACTIVITY_NAME_ALREADY_EXISTS",
            )
        if payload.campaign_code and self._repository.exists_by_campaign_code(
            payload.campaign_code,
            exclude_id=activity.id,
        ):
            raise ConflictError(
                "An activity with this campaign code already exists.",
                code="CAMPAIGN_CODE_ALREADY_EXISTS",
            )

        activity.activity_name = payload.activity_name
        activity.activity_type = payload.activity_type
        activity.notes = payload.notes
        activity.campaign_code = payload.campaign_code
        if payload.email is not None:
            activity.notification_email = str(payload.email)

        refreshed = self._repository.refresh(activity)
        return self._to_response(refreshed)

    def delete(self, activity_id: uuid.UUID) -> None:
        activity = self._repository.get_active_by_id(activity_id)
        if activity is None:
            raise NotFoundError("Activity not found.")
        self._repository.soft_delete(activity)