"""Advance calendar filter business logic."""

import uuid

from app.exceptions.domain import BadRequestError, ConflictError
from app.models.marketing_calendar_filter import MarketingCalendarFilter
from app.repositories.activity_repository import ActivityRepository
from app.repositories.activity_type_repository import ActivityTypeRepository
from app.repositories.category_repository import CategoryRepository
from app.repositories.marketing_calendar_filter_repository import (
    MarketingCalendarFilterRepository,
)
from app.schemas.activity import ActivityListData
from app.schemas.marketing_calendar_filter import CalendarFilterApplyRequest
from app.utils.filter_fingerprint import compute_filter_fingerprint, serialize_id_list


class MarketingCalendarFilterService:
    """Apply and persist marketing calendar advance filters."""

    def __init__(
        self,
        category_repository: CategoryRepository,
        activity_type_repository: ActivityTypeRepository,
        activity_repository: ActivityRepository,
        filter_repository: MarketingCalendarFilterRepository,
    ) -> None:
        self._categories = category_repository
        self._activity_types = activity_type_repository
        self._activities = activity_repository
        self._filters = filter_repository

    def apply_filters(
        self,
        *,
        user_id: uuid.UUID,
        payload: CalendarFilterApplyRequest,
    ) -> tuple[MarketingCalendarFilter, ActivityListData]:
        """Validate criteria, persist preset when new, and return matching activities."""
        category_ids = payload.activity_categories
        type_ids = payload.activity_types

        categories = self._categories.list_by_ids(category_ids)
        if len(categories) != len(set(category_ids)):
            raise BadRequestError(
                "One or more activity category IDs are invalid.",
                code="INVALID_FILTER_CATEGORY_ID",
            )

        types = self._activity_types.list_by_ids(type_ids)
        if len(types) != len(set(type_ids)):
            raise BadRequestError(
                "One or more activity type IDs are invalid.",
                code="INVALID_FILTER_TYPE_ID",
            )

        category_names = {item.category_name for item in categories}
        allowed_type_names: set[str] = set()
        for activity_type in types:
            type_category = activity_type.category
            if type_category is None or type_category in category_names:
                allowed_type_names.add(activity_type.activity_name)

        if not allowed_type_names:
            raise BadRequestError(
                "Selected activity types do not match the chosen categories.",
                code="FILTER_TYPE_CATEGORY_MISMATCH",
            )

        email = str(payload.email).lower()
        fingerprint = compute_filter_fingerprint(
            category_ids=category_ids,
            type_ids=type_ids,
            email=email,
        )

        existing = self._filters.get_by_user_and_fingerprint(user_id, fingerprint)
        if existing is not None:
            raise ConflictError(
                "This filter combination already exists.",
                code="FILTER_ALREADY_EXISTS",
            )

        preset = MarketingCalendarFilter(
            user_id=user_id,
            fingerprint=fingerprint,
            category_ids=serialize_id_list(category_ids),
            type_ids=serialize_id_list(type_ids),
            email=email,
            is_active=True,
        )
        saved = self._filters.create(preset)

        rows, total = self._activities.list_by_activity_type_names(
            activity_type_names=frozenset(allowed_type_names),
            offset=payload.offset,
            limit=payload.limit,
        )
        list_data = ActivityListData.from_page(
            rows,
            total=total,
            page=payload.page,
            limit=payload.limit,
        )
        return saved, list_data