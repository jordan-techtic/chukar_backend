"""Marketing Team Member category routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import require_role
from app.models.user import User, UserRole
from app.repositories.category_repository import CategoryRepository
from app.schemas.category import (
    CategoryCreateRequest,
    CategoryCreateSuccessResponse,
    CategoryData,
)
from app.schemas.common import ApiErrorResponse
from app.services.category_service import CategoryService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member Categories"],
)

MarketingMemberUser = Annotated[User, Depends(require_role(UserRole.MARKETING_TEAM_MEMBER))]

_ERROR_RESPONSES: dict[int, dict] = {
    401: {"model": ApiErrorResponse, "description": "Missing or invalid credentials."},
    403: {"model": ApiErrorResponse, "description": "Forbidden for non marketing-team-member."},
    409: {"model": ApiErrorResponse, "description": "Duplicate category name."},
    422: {"model": ApiErrorResponse, "description": "Request validation failed."},
    500: {"model": ApiErrorResponse, "description": "Unexpected server error."},
}


def get_category_service(db: Annotated[Session, Depends(get_db)]) -> CategoryService:
    """Provide a category service for the request."""
    return CategoryService(CategoryRepository(db))


@router.post(
    "/categories",
    response_model=CategoryCreateSuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a marketing category",
    description=(
        "Creates a new category for marketing calendar activities. "
        "Requires the marketing-team-member role."
    ),
    responses=_ERROR_RESPONSES,
)
def create_category(
    body: CategoryCreateRequest,
    _user: MarketingMemberUser,
    service: Annotated[CategoryService, Depends(get_category_service)],
) -> CategoryCreateSuccessResponse:
    """Create a new marketing category."""
    category = service.create_category(body)
    return CategoryCreateSuccessResponse(
        message="Category created successfully.",
        data=CategoryData.from_category(category),
    )