"""Audit log recording and listing."""

import logging
import uuid

from app.models.audit_log import AuditLog
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.user_repository import UserRepository
from app.schemas.audit_log import AuditLogEntryData, AuditLogListQuery, format_user_display

logger = logging.getLogger(__name__)


class AuditLogService:
    """Records and retrieves marketing module audit logs."""

    def __init__(
        self,
        audit_log_repository: AuditLogRepository,
        user_repository: UserRepository,
    ) -> None:
        self._audit_logs = audit_log_repository
        self._users = user_repository

    def record(
        self,
        *,
        user_id: uuid.UUID | None,
        action: str,
        action_type: str,
        status: str = "SUCCESS",
        system: str = "marketing-calendar",
    ) -> AuditLog:
        """Persist an audit log entry."""
        entry = AuditLog(
            user_id=user_id,
            action=action,
            action_type=action_type,
            status=status,
            system=system,
        )
        return self._audit_logs.create(entry)

    def record_safe(
        self,
        *,
        user_id: uuid.UUID | None,
        action: str,
        action_type: str,
        status: str = "SUCCESS",
        system: str = "marketing-calendar",
    ) -> None:
        """Record an audit log without failing the caller on persistence errors."""
        try:
            self.record(
                user_id=user_id,
                action=action,
                action_type=action_type,
                status=status,
                system=system,
            )
        except Exception:
            logger.exception("Failed to record audit log for action %s", action_type)

    def list_audit_logs(self, query: AuditLogListQuery) -> tuple[list[AuditLogEntryData], int]:
        """Return paginated audit logs with resolved user display names."""
        range_start, range_end = query.parsed_datetime_range()
        rows, total = self._audit_logs.list_entries(
            range_start=range_start,
            range_end=range_end,
            offset=query.offset,
            limit=query.limit,
        )

        user_cache: dict[uuid.UUID, str] = {}
        mapped: list[AuditLogEntryData] = []
        for entry in rows:
            display = "Unknown user"
            if entry.user_id is not None:
                if entry.user_id not in user_cache:
                    user = self._users.get_by_id(entry.user_id)
                    user_cache[entry.user_id] = format_user_display(user)
                display = user_cache[entry.user_id]
            mapped.append(AuditLogEntryData.from_log(entry, user_display=display))
        return mapped, total