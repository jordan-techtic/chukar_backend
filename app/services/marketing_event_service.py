"""Marketing event business logic."""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy.orm import Session

from app.clients.google_analytics_client import GoogleAnalyticsClient
from app.clients.sendgrid_client import SendGridClient
from app.exceptions.domain import BadRequestError, ConflictError, NotFoundError
from app.models.marketing_event import MarketingEvent
from app.repositories.marketing_event_repository import (
    ALLOWED_SORT_COLUMNS,
    MarketingEventRepository,
)
from app.schemas.marketing_event import (
    MarketingEventCreateRequest,
    MarketingEventListData,
    MarketingEventResponse,
    MarketingEventUpdateRequest,
)
from app.schemas.pagination import PaginationParams, build_pagination_meta
from app.utils.datetime_parse import format_iso8601_z, parse_iso8601_datetime


class MarketingEventService:
    """CRUD and integrations for marketing events."""

    def __init__(
        self,
        repository: MarketingEventRepository,
        *,
        sendgrid_client: SendGridClient | None = None,
        analytics_client: GoogleAnalyticsClient | None = None,
    ) -> None:
        self._repository = repository
        self._sendgrid = sendgrid_client or SendGridClient()
        self._analytics = analytics_client or GoogleAnalyticsClient()

    @classmethod
    def from_session(cls, db: Session) -> MarketingEventService:
        """Build service from DB session."""
        return cls(MarketingEventRepository(db))

    def _to_response(self, event: MarketingEvent) -> MarketingEventResponse:
        """Map ORM to API model."""
        cost_value = float(event.cost) if event.cost is not None else None
        return MarketingEventResponse(
            id=event.id,
            title=event.title,
            start_date=format_iso8601_z(event.start_date),
            end_date=format_iso8601_z(event.end_date),
            description=event.description,
            campaign_code=event.campaign_code,
            cost=cost_value,
            email=event.email,
            address=event.address,
            link=event.link,
        )

    def _validate_date_range(self, start, end) -> None:
        if end < start:
            raise BadRequestError(
                "End date must be on or after the start date.",
                code="EVENT_INVALID_DATE_RANGE",
            )

    def list_events(
        self,
        *,
        search: str | None,
        sort: str,
        pagination: PaginationParams,
    ) -> MarketingEventListData:
        """Return paginated active events."""
        sort_key = sort.lstrip("-")
        if sort_key not in ALLOWED_SORT_COLUMNS:
            raise BadRequestError(
                f"Invalid sort field. Allowed values: {', '.join(sorted(ALLOWED_SORT_COLUMNS))}",
                code="INVALID_SORT_FIELD",
            )
        rows, total = self._repository.list_paginated(
            search=search,
            sort=sort,
            offset=pagination.offset,
            limit=pagination.limit,
        )
        meta = build_pagination_meta(total, pagination)
        responses = [self._to_response(row) for row in rows]
        return MarketingEventListData.build(responses, meta)

    def get(self, event_id: uuid.UUID) -> MarketingEventResponse:
        """Return one active event or 404."""
        event = self._repository.get_active_by_id(event_id)
        if event is None:
            raise NotFoundError("Marketing event not found.")
        return self._to_response(event)

    def create(self, payload: MarketingEventCreateRequest) -> MarketingEventResponse:
        """Create event with duplicate checks and side-effect integrations."""
        start_dt = parse_iso8601_datetime(payload.start_date)
        end_dt = parse_iso8601_datetime(payload.end_date)
        self._validate_date_range(start_dt, end_dt)

        if self._repository.exists_duplicate_title_start(title=payload.title, start_date=start_dt):
            raise ConflictError(
                "An event with this title already exists on the same start date.",
                code="EVENT_TITLE_DATE_CONFLICT",
            )

        entity = MarketingEvent(
            title=payload.title,
            start_date=start_dt,
            end_date=end_dt,
            description=payload.description,
            campaign_code=payload.campaign_code,
            cost=payload.cost,
            email=str(payload.email) if payload.email else None,
            address=payload.address,
            link=payload.link,
            is_active=True,
        )
        saved = self._repository.create(entity)

        self._analytics.track_event_created(
            event_title=saved.title,
            campaign_code=saved.campaign_code,
        )
        if saved.email:
            self._sendgrid.send_event_notification(
                to_email=saved.email,
                subject=f"Marketing event scheduled: {saved.title}",
                html_content=f"<p>Your event <strong>{saved.title}</strong> is on the calendar.</p>",
            )

        return self._to_response(saved)

    def update(self, event_id: uuid.UUID, payload: MarketingEventUpdateRequest) -> MarketingEventResponse:
        """Update an existing event."""
        event = self._repository.get_active_by_id(event_id)
        if event is None:
            raise NotFoundError("Marketing event not found.")

        if payload.title is not None:
            event.title = payload.title
        if payload.start_date is not None:
            event.start_date = parse_iso8601_datetime(payload.start_date)
        if payload.end_date is not None:
            event.end_date = parse_iso8601_datetime(payload.end_date)
        if payload.description is not None:
            event.description = payload.description
        if payload.campaign_code is not None:
            event.campaign_code = payload.campaign_code
        if payload.cost is not None:
            event.cost = Decimal(str(payload.cost))
        if payload.email is not None:
            event.email = str(payload.email)
        if payload.address is not None:
            event.address = payload.address
        if payload.link is not None:
            event.link = payload.link

        self._validate_date_range(event.start_date, event.end_date)

        if self._repository.exists_duplicate_title_start(
            title=event.title,
            start_date=event.start_date,
            exclude_id=event.id,
        ):
            raise ConflictError(
                "An event with this title already exists on the same start date.",
                code="EVENT_TITLE_DATE_CONFLICT",
            )

        refreshed = self._repository.refresh(event)
        return self._to_response(refreshed)

    def delete(self, event_id: uuid.UUID) -> None:
        """Soft-delete event."""
        event = self._repository.get_active_by_id(event_id)
        if event is None:
            raise NotFoundError("Marketing event not found.")
        self._repository.soft_delete(event)