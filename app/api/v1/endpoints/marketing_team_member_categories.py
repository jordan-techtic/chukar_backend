"""Marketing team member category routes."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import require_role
from app.models.user import User, UserRole
from app.repositories.category_repository import CategoryRepository
from app.schemas.category import CategoryCreateRequest, CategoryCreateSuccessResponse
from app.core.openapi import COMMON_ERROR_RESPONSES
from app.services.category_service import CategoryService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member — Categories"],
)

marketing_team_member_user = require_role(UserRole.MARKETING_TEAM_MEMBER.value)


def get_category_service(db: Annotated[Session, Depends(get_db)]) -> CategoryService:
    """Provide a category service for the request."""
    return CategoryService(CategoryRepository(db))


@router.post(
    "/categories",
    response_model=CategoryCreateSuccessResponse,
    status_code=201,
    summary="Create a marketing category",
    description=(
        "Creates a new category for marketing calendar activities. "
        "Requires an authenticated marketing team member."
    ),
    operation_id="createMarketingCategory",
    responses={
        201: {"description": "Category created successfully."},
        400: COMMON_ERROR_RESPONSES[400],
        401: COMMON_ERROR_RESPONSES[401],
        403: COMMON_ERROR_RESPONSES[403],
        409: COMMON_ERROR_RESPONSES[409],
        422: COMMON_ERROR_RESPONSES[422],
        500: COMMON_ERROR_RESPONSES[500],
    },
)
def create_category(
    body: CategoryCreateRequest,
    _user: Annotated[User, Depends(marketing_team_member_user)],
    service: Annotated[CategoryService, Depends(get_category_service)],
) -> CategoryCreateSuccessResponse:
    """Create a new marketing activity category."""
    created = service.create_category(body)
    return CategoryCreateSuccessResponse(
        message="Category created successfully.",
        data=created,
    )