"""Marketing team member manage-activity routes and calendar metrics."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.openapi import COMMON_ERROR_RESPONSES
from app.db.session import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.user import User, UserRole
from app.schemas.marketing_activity import (
    MarketingActivityCreateRequest,
    MarketingActivityCreateSuccessResponse,
    MarketingActivityDetailSuccessResponse,
    MarketingActivityListSuccessResponse,
    MarketingActivityUpdateRequest,
    MarketingActivityUpdateSuccessResponse,
)
from app.schemas.marketing_metrics import (
    AudienceBreakdownSuccessResponse,
    EmailPerformanceSuccessResponse,
)
from app.schemas.pagination import PaginationDep
from app.services.audience_breakdown_service import AudienceBreakdownService
from app.services.email_performance_service import EmailPerformanceService
from app.services.marketing_activity_service import MarketingActivityService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member — Manage Activity"],
)


def get_marketing_activity_service(
    db: Annotated[Session, Depends(get_db)],
) -> MarketingActivityService:
    return MarketingActivityService.from_session(db)


def get_email_performance_service() -> EmailPerformanceService:
    return EmailPerformanceService()


def get_audience_breakdown_service() -> AudienceBreakdownService:
    return AudienceBreakdownService()


@router.get(
    "/activities",
    status_code=status.HTTP_200_OK,
    operation_id="listMarketingActivities",
    summary="List marketing activities",
    description=(
        "Paginated list of active activities with optional `search` and `sort` "
        "(activity_name, -activity_name, activity_type, created_at, -created_at). "
        "Any authenticated user may read."
    ),
    response_model=MarketingActivityListSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def list_marketing_activities(
    pagination: PaginationDep,
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[MarketingActivityService, Depends(get_marketing_activity_service)],
    search: str | None = Query(default=None, description="Filter by name, type, or notes."),
    sort: str = Query(default="activity_name", description="Sort field; prefix - for descending."),
) -> MarketingActivityListSuccessResponse:
    _ = user
    data = service.list_activities(search=search, sort=sort, pagination=pagination)
    return MarketingActivityListSuccessResponse(data=data)


@router.get(
    "/activities/{activity_id}",
    status_code=status.HTTP_200_OK,
    operation_id="getMarketingActivity",
    summary="Get marketing activity details",
    description="Returns a single activity by id. Requires authentication. Returns 404 when missing.",
    response_model=MarketingActivityDetailSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def get_marketing_activity(
    activity_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[MarketingActivityService, Depends(get_marketing_activity_service)],
) -> MarketingActivityDetailSuccessResponse:
    _ = user
    data = service.get(activity_id)
    return MarketingActivityDetailSuccessResponse(data=data)


@router.post(
    "/activities",
    status_code=status.HTTP_201_CREATED,
    operation_id="createMarketingActivity",
    summary="Create a marketing activity",
    description=(
        "Creates an activity with unique name and optional unique campaign_code. "
        "Email send activities require `email` and trigger SendGrid when configured. "
        "Requires marketing-team-member role."
    ),
    response_model=MarketingActivityCreateSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def create_marketing_activity(
    body: MarketingActivityCreateRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_role(UserRole.marketing_team_member))],
    service: Annotated[MarketingActivityService, Depends(get_marketing_activity_service)],
) -> MarketingActivityCreateSuccessResponse:
    _ = user
    created = service.create(body)
    db.commit()
    return MarketingActivityCreateSuccessResponse(data=created)


@router.put(
    "/activities/{activity_id}",
    status_code=status.HTTP_200_OK,
    operation_id="updateMarketingActivity",
    summary="Update a marketing activity",
    description="Replaces activity name, type, and notes. Requires marketing-team-member role.",
    response_model=MarketingActivityUpdateSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def update_marketing_activity(
    activity_id: uuid.UUID,
    body: MarketingActivityUpdateRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_role(UserRole.marketing_team_member))],
    service: Annotated[MarketingActivityService, Depends(get_marketing_activity_service)],
) -> MarketingActivityUpdateSuccessResponse:
    _ = user
    updated = service.update(activity_id, body)
    db.commit()
    return MarketingActivityUpdateSuccessResponse(data=updated)


@router.delete(
    "/activities/{activity_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="deleteMarketingActivity",
    summary="Delete a marketing activity",
    description="Soft-deletes an activity by id. Requires marketing-team-member role.",
    responses=COMMON_ERROR_RESPONSES,
)
def delete_marketing_activity(
    activity_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_role(UserRole.marketing_team_member))],
    service: Annotated[MarketingActivityService, Depends(get_marketing_activity_service)],
) -> Response:
    _ = user
    service.delete(activity_id)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/email-performance",
    status_code=status.HTTP_200_OK,
    operation_id="getMarketingEmailPerformance",
    summary="Email performance metrics",
    description="Annual calendar email performance (legacy analytics endpoint).",
    response_model=EmailPerformanceSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
    tags=["Marketing Team Member — Annual Calendar Metrics"],
)
def get_email_performance(
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[EmailPerformanceService, Depends(get_email_performance_service)],
    year: int = Query(default=datetime.now().year, ge=2000, le=2100),
    campaign_code: str | None = Query(default=None, max_length=50),
) -> EmailPerformanceSuccessResponse:
    _ = user
    data = service.get_metrics(year=year, campaign_code=campaign_code)
    return EmailPerformanceSuccessResponse(data=data)


@router.get(
    "/audience-breakdown",
    status_code=status.HTTP_200_OK,
    operation_id="getMarketingAudienceBreakdown",
    summary="Audience breakdown metrics",
    description="Annual calendar audience metrics (legacy analytics endpoint).",
    response_model=AudienceBreakdownSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
    tags=["Marketing Team Member — Annual Calendar Metrics"],
)
def get_audience_breakdown(
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[AudienceBreakdownService, Depends(get_audience_breakdown_service)],
    campaign_code: str = Query(..., min_length=1, max_length=50),
) -> AudienceBreakdownSuccessResponse:
    _ = user
    data = service.get_breakdown(campaign_code=campaign_code)
    return AudienceBreakdownSuccessResponse(data=data)