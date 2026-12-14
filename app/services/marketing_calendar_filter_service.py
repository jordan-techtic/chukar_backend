"""Advance calendar filter business logic (CF-309)."""

import json
import uuid
from collections import Counter
from dataclasses import dataclass

from app.exceptions.domain import BadRequestError, ConflictError, NotFoundError
from app.models.activity_type import ActivityType
from app.models.category import Category
from app.models.marketing_calendar_filter import MarketingCalendarFilter
from app.repositories.activity_repository import ActivityRepository
from app.repositories.activity_type_repository import ActivityTypeRepository
from app.repositories.category_repository import CategoryRepository
from app.repositories.marketing_calendar_filter_repository import (
    MarketingCalendarFilterRepository,
)
from app.schemas.activity import ActivityListData
from app.schemas.marketing_calendar_filter import CalendarFilterApplyRequest
from app.services.audit_log_service import AuditLogService, audit_scope
from app.utils.filter_fingerprint import compute_filter_fingerprint, serialize_id_list


@dataclass(frozen=True)
class FilterApplyResult:
    """Outcome of applying a filter: the preset, one page of results, and whether it is new."""

    preset: MarketingCalendarFilter
    results: ActivityListData
    created: bool


def _normalize_category(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip().casefold()
    return stripped or None


class MarketingCalendarFilterService:
    """
    Apply and persist marketing calendar advance filters.

    Semantics:
    - A preset is the (user, categories, types, email) combination; ``page``/``limit`` are
      never part of it.
    - ``POST /filters`` is idempotent: re-applying an existing preset returns it with
      results (HTTP 200); only a newly saved preset yields HTTP 201.
    - Every selected activity type must belong to one of the selected categories
      (``ActivityType.category`` equals ``Category.category_name``, case-insensitive).
      Types without a category, or in a non-selected category, are rejected with 400 —
      never silently dropped, never treated as wildcards.
    - The same id repeated inside one request body is a 409 (duplicate criteria).
    """

    def __init__(
        self,
        category_repository: CategoryRepository,
        activity_type_repository: ActivityTypeRepository,
        activity_repository: ActivityRepository,
        filter_repository: MarketingCalendarFilterRepository,
        audit_log_service: AuditLogService | None = None,
    ) -> None:
        self._categories = category_repository
        self._activity_types = activity_type_repository
        self._activities = activity_repository
        self._filters = filter_repository
        self._audit = audit_log_service

    # --------------------------------------------------------------- validation

    @staticmethod
    def _reject_duplicates(ids: list[uuid.UUID], field: str) -> None:
        duplicates = sorted(str(value) for value, count in Counter(ids).items() if count > 1)
        if duplicates:
            raise ConflictError(
                f"Duplicate filter criteria in {field}: {', '.join(duplicates)}.",
                code="DUPLICATE_FILTER_CRITERIA",
            )

    def _load_categories(self, category_ids: list[uuid.UUID]) -> list[Category]:
        categories = self._categories.list_by_ids(category_ids)
        if len(categories) != len(set(category_ids)):
            raise BadRequestError(
                "One or more activity category IDs are invalid.",
                code="INVALID_FILTER_CATEGORY_ID",
            )
        return categories

    def _load_types(self, type_ids: list[uuid.UUID]) -> list[ActivityType]:
        types = self._activity_types.list_by_ids(type_ids)
        if len(types) != len(set(type_ids)):
            raise BadRequestError(
                "One or more activity type IDs are invalid.",
                code="INVALID_FILTER_TYPE_ID",
            )
        return types

    @staticmethod
    def _matching_type_names(
        categories: list[Category],
        types: list[ActivityType],
    ) -> frozenset[str]:
        """Return the type names to filter on, or raise when any type is outside the categories."""
        selected = {_normalize_category(item.category_name) for item in categories}
        mismatched: dict[str, str] = {}
        for activity_type in types:
            type_category = _normalize_category(activity_type.category)
            if type_category is None:
                mismatched[str(activity_type.id)] = (
                    f"Activity type '{activity_type.activity_name}' has no category."
                )
            elif type_category not in selected:
                mismatched[str(activity_type.id)] = (
                    f"Activity type '{activity_type.activity_name}' belongs to category "
                    f"'{activity_type.category}', which is not selected."
                )
        if mismatched:
            raise BadRequestError(
                "Selected activity types do not match the chosen categories.",
                code="FILTER_TYPE_CATEGORY_MISMATCH",
                fields=mismatched,
            )
        return frozenset(item.activity_name for item in types)

    def _resolve_type_names(
        self,
        category_ids: list[uuid.UUID],
        type_ids: list[uuid.UUID],
    ) -> frozenset[str]:
        categories = self._load_categories(category_ids)
        types = self._load_types(type_ids)
        return self._matching_type_names(categories, types)

    def _results(self, type_names: frozenset[str], *, page: int, limit: int) -> ActivityListData:
        rows, total = self._activities.list_by_activity_type_names(
            activity_type_names=type_names,
            offset=(page - 1) * limit,
            limit=limit,
        )
        return ActivityListData.from_page(rows, total=total, page=page, limit=limit)

    # ---------------------------------------------------------------- use cases

    def apply_filters(
        self,
        *,
        user_id: uuid.UUID,
        payload: CalendarFilterApplyRequest,
    ) -> FilterApplyResult:
        """Validate criteria, save the preset if new (audited), and return one results page."""
        email = str(payload.email).lower()
        with audit_scope(
            self._audit,
            user_id=user_id,
            action=f"Saved calendar filter for {email}",
            action_type="Create",
        ) as audit:
            self._reject_duplicates(payload.activity_categories, "activity_categories")
            self._reject_duplicates(payload.activity_types, "activity_types")
            type_names = self._resolve_type_names(
                payload.activity_categories,
                payload.activity_types,
            )
            fingerprint = compute_filter_fingerprint(
                category_ids=payload.activity_categories,
                type_ids=payload.activity_types,
                email=email,
            )
            preset = self._filters.get_by_user_and_fingerprint(user_id, fingerprint)
            created = preset is None
            if preset is None:
                audit.stage()
                preset = self._filters.create(
                    MarketingCalendarFilter(
                        user_id=user_id,
                        fingerprint=fingerprint,
                        category_ids=serialize_id_list(payload.activity_categories),
                        type_ids=serialize_id_list(payload.activity_types),
                        email=email,
                        is_active=True,
                    )
                )
        results = self._results(type_names, page=payload.page, limit=payload.limit)
        return FilterApplyResult(preset=preset, results=results, created=created)

    def list_presets(self, *, user_id: uuid.UUID) -> list[MarketingCalendarFilter]:
        """Return the user's saved presets."""
        return self._filters.list_for_user(user_id)

    def get_preset(self, *, user_id: uuid.UUID, filter_id: uuid.UUID) -> MarketingCalendarFilter:
        """Return one of the user's presets or raise 404."""
        preset = self._filters.get_for_user(filter_id, user_id)
        if preset is None:
            raise NotFoundError("Filter not found.", code="FILTER_NOT_FOUND")
        return preset

    def apply_preset(
        self,
        *,
        user_id: uuid.UUID,
        filter_id: uuid.UUID,
        page: int,
        limit: int,
    ) -> FilterApplyResult:
        """Re-run a saved preset (read-only) for the requested page."""
        preset = self.get_preset(user_id=user_id, filter_id=filter_id)
        category_ids = [uuid.UUID(value) for value in _load_id_list(preset.category_ids)]
        type_ids = [uuid.UUID(value) for value in _load_id_list(preset.type_ids)]
        type_names = self._resolve_type_names(category_ids, type_ids)
        results = self._results(type_names, page=page, limit=limit)
        return FilterApplyResult(preset=preset, results=results, created=False)

    def delete_preset(self, *, user_id: uuid.UUID, filter_id: uuid.UUID) -> None:
        """Delete one of the user's presets (audited)."""
        with audit_scope(
            self._audit,
            user_id=user_id,
            action=f"Deleted calendar filter {filter_id}",
            action_type="Delete",
        ) as audit:
            preset = self.get_preset(user_id=user_id, filter_id=filter_id)
            audit.stage()
            self._filters.delete(preset)


def _load_id_list(raw: str) -> list[str]:
    values = json.loads(raw or "[]")
    return [str(value) for value in values] if isinstance(values, list) else []
