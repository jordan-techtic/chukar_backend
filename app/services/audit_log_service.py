"""Audit log recording and listing."""

from __future__ import annotations

import logging
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

from app.exceptions.domain import AppError
from app.models.audit_log import AuditLog
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.user_repository import UserRepository
from app.schemas.audit_log import AuditLogEntryData, AuditLogListQuery, format_user_display

logger = logging.getLogger(__name__)

STATUS_SUCCESS = "SUCCESS"
STATUS_FAILED = "FAILED"


class AuditAction:
    """
    Handle yielded by :func:`audit_scope`.

    Call :meth:`stage` right before the repository call that commits the change: the
    SUCCESS row is flushed into the same transaction, so it is committed together with
    the change (or rolled back with it).
    """

    def __init__(
        self,
        service: AuditLogService | None,
        *,
        user_id: uuid.UUID | None,
        action: str,
        action_type: str,
        system: str,
    ) -> None:
        self._service = service
        self.user_id = user_id
        self.action = action
        self.action_type = action_type
        self.system = system
        self.staged = False

    def stage(self, action: str | None = None) -> None:
        """Flush the SUCCESS audit row into the caller's pending transaction."""
        if action is not None:
            self.action = action
        if self._service is None or self.staged:
            return
        self._service.stage(
            user_id=self.user_id,
            action=self.action,
            action_type=self.action_type,
            status=STATUS_SUCCESS,
            system=self.system,
        )
        self.staged = True


@contextmanager
def audit_scope(
    service: AuditLogService | None,
    *,
    user_id: uuid.UUID | None,
    action: str,
    action_type: str,
    system: str = "marketing-calendar",
) -> Iterator[AuditAction]:
    """
    Audit a mutating use case.

    Success: the body calls ``audit.stage()`` before committing. Failure: when the body
    raises a domain error (:class:`AppError`, e.g. 404/409/400), pending changes are rolled
    back and a FAILED row is committed, then the error propagates unchanged. A ``None``
    service makes this a no-op (unit tests, callers without audit wiring).
    """
    handle = AuditAction(
        service,
        user_id=user_id,
        action=action,
        action_type=action_type,
        system=system,
    )
    try:
        yield handle
    except AppError as exc:
        if service is not None:
            service.record_failure(
                user_id=user_id,
                action=f"{handle.action} (failed: {exc.message})",
                action_type=action_type,
                system=system,
            )
        raise


class AuditLogService:
    """Records and retrieves marketing module audit logs."""

    def __init__(
        self,
        audit_log_repository: AuditLogRepository,
        user_repository: UserRepository | None = None,
    ) -> None:
        self._audit_logs = audit_log_repository
        self._users = user_repository

    @staticmethod
    def _entry(
        *,
        user_id: uuid.UUID | None,
        action: str,
        action_type: str,
        status: str,
        system: str,
    ) -> AuditLog:
        return AuditLog(
            user_id=user_id,
            action=action,
            action_type=action_type,
            status=status,
            system=system,
        )

    def record(
        self,
        *,
        user_id: uuid.UUID | None,
        action: str,
        action_type: str,
        status: str = STATUS_SUCCESS,
        system: str = "marketing-calendar",
    ) -> AuditLog:
        """Persist and commit an audit log entry (for callers whose change is already committed)."""
        entry = self._entry(
            user_id=user_id,
            action=action,
            action_type=action_type,
            status=status,
            system=system,
        )
        return self._audit_logs.create(entry)

    def stage(
        self,
        *,
        user_id: uuid.UUID | None,
        action: str,
        action_type: str,
        status: str = STATUS_SUCCESS,
        system: str = "marketing-calendar",
    ) -> AuditLog:
        """Add + flush an audit entry without committing (joins the caller's transaction)."""
        entry = self._entry(
            user_id=user_id,
            action=action,
            action_type=action_type,
            status=status,
            system=system,
        )
        return self._audit_logs.add(entry)

    def record_safe(
        self,
        *,
        user_id: uuid.UUID | None,
        action: str,
        action_type: str,
        status: str = STATUS_SUCCESS,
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

    def record_failure(
        self,
        *,
        user_id: uuid.UUID | None,
        action: str,
        action_type: str,
        system: str = "marketing-calendar",
    ) -> None:
        """Discard the failed change's pending state and commit a FAILED audit row."""
        try:
            self._audit_logs.rollback()
            self.record(
                user_id=user_id,
                action=action,
                action_type=action_type,
                status=STATUS_FAILED,
                system=system,
            )
        except Exception:
            logger.exception("Failed to record FAILED audit log for action %s", action_type)

    def list_audit_logs(self, query: AuditLogListQuery) -> tuple[list[AuditLogEntryData], int]:
        """Return paginated audit logs with user display names (one IN query for users)."""
        rows, total = self._audit_logs.list_entries(
            bounds=query.parsed_bounds(),
            offset=query.offset,
            limit=query.limit,
        )
        users = self._audit_logs.get_users_by_ids(
            entry.user_id for entry in rows if entry.user_id is not None
        )
        mapped: list[AuditLogEntryData] = []
        for entry in rows:
            display = "Unknown user"
            if entry.user_id is not None:
                display = format_user_display(users.get(entry.user_id))
            mapped.append(AuditLogEntryData.from_log(entry, user_display=display))
        return mapped, total
