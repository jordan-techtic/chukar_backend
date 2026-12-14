"""Marketing Team Member audit log routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.user_repository import UserRepository
from app.schemas.audit_log import (
    AuditLogListData,
    AuditLogListQuery,
    AuditLogListSuccessResponse,
)
from app.schemas.common import ApiErrorResponse
from app.services.audit_log_service import AuditLogService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member Audit Logs"],
)

# CF-317 spec: any authenticated user may read audit logs (role scoping is an open
# product question; see ticket feasibility questions).
AuthenticatedUser = Annotated[User, Depends(get_current_user)]

_ERROR_RESPONSES: dict[int, dict] = {
    401: {"model": ApiErrorResponse, "description": "Missing or invalid credentials."},
    422: {"model": ApiErrorResponse, "description": "Request validation failed."},
    500: {"model": ApiErrorResponse, "description": "Unexpected server error."},
}


def get_audit_log_service(db: Annotated[Session, Depends(get_db)]) -> AuditLogService:
    """Provide audit log service for the request."""
    return AuditLogService(AuditLogRepository(db), UserRepository(db))


def get_audit_log_list_query(
    start_date: str | None = Query(
        default=None,
        description="Filter logs on or after this date (YYYY-MM-DD or ISO 8601 datetime).",
        examples=["2026-09-01T00:00:00Z"],
    ),
    end_date: str | None = Query(
        default=None,
        description="Filter logs on or before this date (YYYY-MM-DD or ISO 8601 datetime).",
        examples=["2026-09-30T23:59:59Z"],
    ),
    page: int = Query(1, ge=1, description="Page number (1-based)."),
    limit: int = Query(20, ge=1, le=100, description="Page size (max 100)."),
) -> AuditLogListQuery:
    """Parse audit log list query parameters."""
    try:
        return AuditLogListQuery(
            start_date=start_date,
            end_date=end_date,
            page=page,
            limit=limit,
        )
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc


@router.get(
    "/audit-logs",
    response_model=AuditLogListSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="List audit logs",
    description=(
        "Returns a paginated list of marketing module audit log entries with optional "
        "`start_date` and `end_date` filters. Each row includes `timestamp`, `action`, "
        "`action_type`, `user`, `status`, and `system`. Logs are team-wide (all marketing "
        "team members' create/update/delete actions, SUCCESS and FAILED). A date-only "
        "`end_date` includes that whole day. Requires authentication (CF-317)."
    ),
    responses=_ERROR_RESPONSES,
)
def list_audit_logs(
    _user: AuthenticatedUser,
    service: Annotated[AuditLogService, Depends(get_audit_log_service)],
    query: Annotated[AuditLogListQuery, Depends(get_audit_log_list_query)],
) -> AuditLogListSuccessResponse:
    """List audit logs for the marketing team member module."""
    rows, total = service.list_audit_logs(query)
    data = AuditLogListData.from_page(rows, total=total, page=query.page, limit=query.limit)
    return AuditLogListSuccessResponse(
        message="Audit logs retrieved successfully.",
        data=data,
    )