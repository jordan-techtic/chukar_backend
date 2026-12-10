"""API health endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app.db.session import check_database_connectivity

router = APIRouter(tags=["Health"])


@router.get("/health", operation_id="apiV1HealthCheck")
def api_v1_health_check() -> dict[str, object]:
    """Public readiness probe for the v1 API."""
    db_ok = False
    try:
        db_ok = check_database_connectivity()
    except Exception:  # noqa: BLE001
        db_ok = False
    return {
        "success": True,
        "message": "Service is healthy." if db_ok else "Service is up; database check failed.",
        "data": {"database": db_ok},
    }