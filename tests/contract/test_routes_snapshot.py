"""Every public API route is pinned in routes_snapshot.txt.

Removing or renaming an endpoint breaks API clients (e.g. CF-322's POST /users was once
silently replaced by POST /invite). A route that disappears fails this test; a deliberate
removal must edit routes_snapshot.txt so the change is visible in review. New routes must
be added to the snapshot too, so it stays the single source of truth.
"""

from pathlib import Path

import pytest

from app.core.config import get_settings
from app.main import create_app

SNAPSHOT = Path(__file__).with_name("routes_snapshot.txt")
_METHODS = ("get", "post", "put", "patch", "delete")


def _current_routes(monkeypatch: pytest.MonkeyPatch) -> set[str]:
    monkeypatch.setenv("DOCS_ENABLED", "true")
    get_settings.cache_clear()
    spec = create_app().openapi()
    return {
        f"{method.upper()} {path}"
        for path, operations in spec["paths"].items()
        for method in operations
        if method in _METHODS
    }


def _snapshot() -> set[str]:
    return {line.strip() for line in SNAPSHOT.read_text().splitlines() if line.strip()}


def test_no_pinned_route_was_removed(monkeypatch: pytest.MonkeyPatch) -> None:
    missing = sorted(_snapshot() - _current_routes(monkeypatch))
    assert not missing, (
        "These API routes disappeared (renamed or removed). Restore them, or if the removal "
        f"is intended and agreed, delete them from {SNAPSHOT.name}: {missing}"
    )


def test_new_routes_are_pinned(monkeypatch: pytest.MonkeyPatch) -> None:
    unpinned = sorted(_current_routes(monkeypatch) - _snapshot())
    assert not unpinned, f"Add these new routes to {SNAPSHOT.name}: {unpinned}"
