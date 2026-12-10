"""Marketing team member category management routes."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.openapi import COMMON_ERROR_RESPONSES
from app.db.session import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.user import User, UserRole
from app.schemas.marketing_category import (
    CategoryCreateRequest,
    CategoryCreateSuccessResponse,
    CategoryListSuccessResponse,
    CategoryUpdateRequest,
    CategoryUpdateSuccessResponse,
)
from app.schemas.pagination import PaginationDep
from app.services.marketing_category_service import MarketingCategoryService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member — Categories"],
)


def get_marketing_category_service(
    db: Annotated[Session, Depends(get_db)],
) -> MarketingCategoryService:
    return MarketingCategoryService.from_session(db)


@router.get(
    "/categories",
    status_code=status.HTTP_200_OK,
    operation_id="listMarketingCategories",
    summary="List marketing categories",
    description=(
        "Returns paginated active categories with optional `search` on name or description. "
        "Requires Bearer JWT authentication."
    ),
    response_model=CategoryListSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def list_marketing_categories(
    pagination: PaginationDep,
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[MarketingCategoryService, Depends(get_marketing_category_service)],
    search: str | None = Query(default=None, description="Filter categories by name or description."),
) -> CategoryListSuccessResponse:
    _ = user
    data = service.list_categories(search=search, pagination=pagination)
    return CategoryListSuccessResponse(data=data)


@router.post(
    "/categories",
    status_code=status.HTTP_201_CREATED,
    operation_id="createMarketingCategory",
    summary="Create a marketing category",
    description=(
        "Creates a category with unique name and optional description. "
        "Requires marketing-team-member role."
    ),
    response_model=CategoryCreateSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def create_marketing_category(
    body: CategoryCreateRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_role(UserRole.marketing_team_member))],
    service: Annotated[MarketingCategoryService, Depends(get_marketing_category_service)],
) -> CategoryCreateSuccessResponse:
    _ = user
    created = service.create(body)
    db.commit()
    return CategoryCreateSuccessResponse(data=created)


@router.put(
    "/categories/{category_id}",
    status_code=status.HTTP_200_OK,
    operation_id="updateMarketingCategory",
    summary="Update a marketing category",
    description="Updates category name and description. Requires marketing-team-member role.",
    response_model=CategoryUpdateSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def update_marketing_category(
    category_id: uuid.UUID,
    body: CategoryUpdateRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_role(UserRole.marketing_team_member))],
    service: Annotated[MarketingCategoryService, Depends(get_marketing_category_service)],
) -> CategoryUpdateSuccessResponse:
    _ = user
    updated = service.update(category_id, body)
    db.commit()
    return CategoryUpdateSuccessResponse(data=updated)


@router.delete(
    "/categories/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="deleteMarketingCategory",
    summary="Delete a marketing category",
    description="Soft-deletes a category by id. Requires marketing-team-member role.",
    responses=COMMON_ERROR_RESPONSES,
)
def delete_marketing_category(
    category_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_role(UserRole.marketing_team_member))],
    service: Annotated[MarketingCategoryService, Depends(get_marketing_category_service)],
) -> Response:
    _ = user
    service.delete(category_id)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)