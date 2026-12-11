"""Marketing Team Member analytics metrics routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.dependencies.auth import get_current_user, require_role
from app.models.user import User, UserRole
from app.schemas.common import ApiErrorResponse
from app.schemas.marketing_metrics import (
    AudienceBreakdownData,
    AudienceBreakdownQuery,
    AudienceBreakdownSuccessResponse,
    EmailPerformanceData,
    EmailPerformanceQuery,
    EmailPerformanceSuccessResponse,
)
from app.services.marketing_metrics_service import MarketingMetricsService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member Annual Calendar"],
)

MarketingMemberUser = Annotated[User, Depends(require_role(UserRole.MARKETING_TEAM_MEMBER))]
AuthenticatedUser = Annotated[User, Depends(get_current_user)]

_ERROR_RESPONSES: dict[int, dict] = {
    400: {"model": ApiErrorResponse, "description": "Invalid query parameters."},
    401: {"model": ApiErrorResponse, "description": "Missing or invalid credentials."},
    403: {"model": ApiErrorResponse, "description": "Forbidden for this role."},
    422: {"model": ApiErrorResponse, "description": "Request validation failed."},
    500: {"model": ApiErrorResponse, "description": "Unexpected server error."},
}


def get_marketing_metrics_service() -> MarketingMetricsService:
    """Provide marketing metrics service for the request."""
    return MarketingMetricsService()


def get_email_performance_query(
    year: int | None = Query(
        default=None,
        ge=2000,
        le=2100,
        description="Calendar year (defaults to current year).",
        examples=[2023],
    ),
    campaign_code: str | None = Query(
        default=None,
        max_length=50,
        description="Optional campaign code filter.",
        examples=["C3-M9-Y26"],
    ),
) -> EmailPerformanceQuery:
    """Parse email performance query parameters."""
    return EmailPerformanceQuery(year=year, campaign_code=campaign_code)


def get_audience_breakdown_query(
    campaign_code: str = Query(
        ...,
        min_length=1,
        max_length=50,
        description="Campaign code for audience metrics.",
        examples=["C3-M9-Y26"],
    ),
) -> AudienceBreakdownQuery:
    """Parse audience breakdown query parameters."""
    return AudienceBreakdownQuery(campaign_code=campaign_code)


@router.get(
    "/email-performance",
    response_model=EmailPerformanceSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Email performance metrics",
    description=(
        "Returns opens, clicks, conversions, and revenue for the requested year "
        "and optional `campaign_code`. Requires authentication."
    ),
    responses=_ERROR_RESPONSES,
)
def get_email_performance(
    _user: AuthenticatedUser,
    service: Annotated[MarketingMetricsService, Depends(get_marketing_metrics_service)],
    query: Annotated[EmailPerformanceQuery, Depends(get_email_performance_query)],
) -> EmailPerformanceSuccessResponse:
    """Fetch email performance metrics."""
    data: EmailPerformanceData = service.get_email_performance(query)
    return EmailPerformanceSuccessResponse(
        message="Email performance retrieved successfully.",
        data=data,
    )


@router.get(
    "/audience-breakdown",
    response_model=AudienceBreakdownSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Audience breakdown metrics",
    description=(
        "Returns recipient, bounce, and unsubscribe counts for a `campaign_code`. "
        "Requires marketing-team-member authentication."
    ),
    responses=_ERROR_RESPONSES,
)
def get_audience_breakdown(
    _user: MarketingMemberUser,
    service: Annotated[MarketingMetricsService, Depends(get_marketing_metrics_service)],
    query: Annotated[AudienceBreakdownQuery, Depends(get_audience_breakdown_query)],
) -> AudienceBreakdownSuccessResponse:
    """Fetch audience breakdown metrics."""
    data: AudienceBreakdownData = service.get_audience_breakdown(query)
    return AudienceBreakdownSuccessResponse(
        message="Audience breakdown retrieved successfully.",
        data=data,
    )