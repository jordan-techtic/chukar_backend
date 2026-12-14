"""Global mapping of DB integrity errors and in-endpoint pydantic errors."""

import sqlite3

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError

from app.exceptions.handlers import register_exception_handlers
from app.main import create_app
from app.repositories.category_repository import CategoryRepository

CATEGORIES_URL = "/api/v1/marketing-team-member/categories"


class _Secret(BaseModel):
    password: str = Field(..., min_length=50)


class _PgOrig(Exception):
    def __init__(self, sqlstate: str) -> None:
        super().__init__("pg error")
        self.sqlstate = sqlstate


def _probe_app() -> TestClient:
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/unique-sqlite")
    def unique_sqlite() -> None:
        orig = sqlite3.IntegrityError("UNIQUE constraint failed: categories.category_name")
        raise IntegrityError("INSERT ...", {}, orig)

    @app.get("/unique-pg")
    def unique_pg() -> None:
        raise IntegrityError("INSERT ...", {}, _PgOrig("23505"))

    @app.get("/fk-pg")
    def fk_pg() -> None:
        raise IntegrityError("INSERT ...", {}, _PgOrig("23503"))

    @app.get("/not-null-sqlite")
    def not_null_sqlite() -> None:
        raise IntegrityError("INSERT ...", {}, sqlite3.IntegrityError("NOT NULL constraint failed"))

    @app.get("/pydantic-inside-endpoint")
    def pydantic_inside() -> None:
        _Secret(password="hunter2-super-secret")

    @app.post("/request-validation")
    def request_validation(body: _Secret) -> None:
        return None

    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.parametrize("path", ["/unique-sqlite", "/unique-pg"])
def test_unique_violation_maps_to_409(path: str) -> None:
    response = _probe_app().get(path)
    assert response.status_code == 409
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "CONFLICT"
    assert "INSERT" not in response.text


@pytest.mark.parametrize("path", ["/fk-pg", "/not-null-sqlite"])
def test_other_integrity_errors_map_to_400(path: str) -> None:
    response = _probe_app().get(path)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "CONSTRAINT_VIOLATION"


def test_pydantic_error_inside_endpoint_is_422_without_input() -> None:
    response = _probe_app().get("/pydantic-inside-endpoint")
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert "hunter2" not in response.text
    for item in body["detail"]:
        assert set(item) <= {"type", "loc", "msg"}


def test_request_validation_does_not_echo_input() -> None:
    response = _probe_app().post("/request-validation", json={"password": "hunter2-secret"})
    assert response.status_code == 422
    assert "hunter2" not in response.text
    for item in response.json()["detail"]:
        assert "input" not in item and "ctx" not in item


def test_concurrent_duplicate_create_is_409_and_session_recovers(
    marketing_tables, member_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two identical submissions racing past the service pre-check -> 409, never 500.

    Uses the real ``get_db`` (no override) so rollback-on-error is exercised.
    """
    client = TestClient(create_app(), raise_server_exceptions=False)
    payload = {"category_name": "Race Category", "description": "x"}
    assert client.post(CATEGORIES_URL, headers=member_headers, json=payload).status_code == 201

    # Simulate the race: the second request's existence check sees nothing.
    monkeypatch.setattr(CategoryRepository, "get_by_name", lambda *_a, **_k: None)
    second = client.post(CATEGORIES_URL, headers=member_headers, json=payload)
    assert second.status_code == 409, second.text
    assert second.json()["error"]["code"] == "CONFLICT"

    monkeypatch.undo()
    # The pooled connection was rolled back: subsequent requests still work.
    listing = client.get(CATEGORIES_URL, headers=member_headers)
    assert listing.status_code == 200
    other = client.post(
        CATEGORIES_URL, headers=member_headers, json={"category_name": "After", "description": "x"}
    )
    assert other.status_code == 201
