"""Marketing Team Member category routes."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.user import User, UserRole
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.category_repository import CategoryRepository
from app.schemas.category import (
    CategoryCreateRequest,
    CategoryCreateSuccessResponse,
    CategoryData,
    CategoryListData,
    CategoryListSuccessResponse,
    CategoryUpdateRequest,
    CategoryUpdateSuccessResponse,
)
from app.schemas.common import ApiErrorResponse
from app.schemas.pagination import PaginationParams
from app.services.audit_log_service import AuditLogService
from app.services.category_service import CategoryService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member Categories"],
)

MarketingMemberUser = Annotated[User, Depends(require_role(UserRole.MARKETING_TEAM_MEMBER))]
AuthenticatedUser = Annotated[User, Depends(get_current_user)]

_ERROR_RESPONSES: dict[int, dict] = {
    401: {"model": ApiErrorResponse, "description": "Missing or invalid credentials."},
    403: {"model": ApiErrorResponse, "description": "Forbidden for non marketing-team-member."},
    404: {"model": ApiErrorResponse, "description": "Category not found."},
    409: {"model": ApiErrorResponse, "description": "Duplicate category name."},
    422: {"model": ApiErrorResponse, "description": "Request validation failed."},
    500: {"model": ApiErrorResponse, "description": "Unexpected server error."},
}


def get_category_service(db: Annotated[Session, Depends(get_db)]) -> CategoryService:
    """Provide a category service for the request."""
    return CategoryService(
        CategoryRepository(db),
        audit_log_service=AuditLogService(AuditLogRepository(db)),
    )


def get_pagination(
    page: int = Query(1, ge=1, description="Page number (1-based)."),
    limit: int = Query(20, ge=1, le=100, description="Page size (max 100)."),
) -> PaginationParams:
    """Parse pagination query parameters."""
    return PaginationParams(page=page, limit=limit)


@router.get(
    "/categories",
    response_model=CategoryListSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="List marketing categories",
    description=(
        "Returns paginated active categories with optional `search` on name or description. "
        "Requires authentication."
    ),
    responses=_ERROR_RESPONSES,
)
def list_categories(
    _user: AuthenticatedUser,
    service: Annotated[CategoryService, Depends(get_category_service)],
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
    search: str | None = Query(default=None, description="Filter by category name or description."),
) -> CategoryListSuccessResponse:
    """List categories with pagination and optional search."""
    rows, total = service.list_categories(search=search, pagination=pagination)
    data = CategoryListData.from_page(
        rows,
        total=total,
        page=pagination.page,
        limit=pagination.limit,
    )
    return CategoryListSuccessResponse(
        message="Categories retrieved successfully.",
        data=data,
    )


@router.post(
    "/categories",
    response_model=CategoryCreateSuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a marketing category",
    description=(
        "Creates a new category for marketing calendar activities. "
        "Duplicate names return 409. Requires the marketing-team-member role."
    ),
    responses=_ERROR_RESPONSES,
)
def create_category(
    body: CategoryCreateRequest,
    user: MarketingMemberUser,
    service: Annotated[CategoryService, Depends(get_category_service)],
) -> CategoryCreateSuccessResponse:
    """Create a new marketing category."""
    category = service.create_category(body, actor_user_id=user.id)
    return CategoryCreateSuccessResponse(
        message="Category created successfully.",
        data=CategoryData.from_category(category),
    )


@router.put(
    "/categories/{category_id}",
    response_model=CategoryUpdateSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a marketing category",
    description=(
        "Updates an existing category by id. Duplicate names return 409. "
        "Requires the marketing-team-member role."
    ),
    responses=_ERROR_RESPONSES,
)
def update_category(
    category_id: uuid.UUID,
    body: CategoryUpdateRequest,
    user: MarketingMemberUser,
    service: Annotated[CategoryService, Depends(get_category_service)],
) -> CategoryUpdateSuccessResponse:
    """Update a marketing category."""
    category = service.update_category(category_id, body, actor_user_id=user.id)
    return CategoryUpdateSuccessResponse(
        message="Category updated successfully.",
        data=CategoryData.from_category(category),
    )


@router.delete(
    "/categories/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a marketing category",
    description="Soft-deletes a category by id. Returns 404 when not found.",
    responses=_ERROR_RESPONSES,
)
def delete_category(
    category_id: uuid.UUID,
    user: MarketingMemberUser,
    service: Annotated[CategoryService, Depends(get_category_service)],
) -> None:
    """Delete a marketing category."""
    service.delete_category(category_id, actor_user_id=user.id)