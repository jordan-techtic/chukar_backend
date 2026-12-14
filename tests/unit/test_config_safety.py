"""Startup configuration guards."""

import pytest
from pydantic import ValidationError

from app.core.config import DEFAULT_JWT_SECRET_PLACEHOLDER, Settings

STRONG = "x" * 48


def _settings(monkeypatch: pytest.MonkeyPatch, **env: str) -> Settings:
    for key in ("ENVIRONMENT", "JWT_SECRET", "DOCS_ENABLED"):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    return Settings(_env_file=None)


def test_environment_defaults_to_production(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = _settings(monkeypatch, JWT_SECRET=STRONG)
    assert settings.environment == "production"
    assert settings.api_docs_enabled is False


@pytest.mark.parametrize("environment", ["production", "staging"])
@pytest.mark.parametrize(
    "secret",
    [None, "", DEFAULT_JWT_SECRET_PLACEHOLDER, "changeme", "short-secret"],
)
def test_weak_jwt_secret_rejected_outside_development(
    monkeypatch: pytest.MonkeyPatch, environment: str, secret: str | None
) -> None:
    env = {"ENVIRONMENT": environment}
    if secret is not None:
        env["JWT_SECRET"] = secret
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        _settings(monkeypatch, **env)


def test_development_allows_placeholder_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = _settings(monkeypatch, ENVIRONMENT="development")
    assert settings.jwt_secret == DEFAULT_JWT_SECRET_PLACEHOLDER
    assert settings.api_docs_enabled is True


def test_environment_case_insensitive_and_validated(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _settings(monkeypatch, ENVIRONMENT="Staging", JWT_SECRET=STRONG).environment == (
        "staging"
    )
    with pytest.raises(ValidationError):
        _settings(monkeypatch, ENVIRONMENT="prod", JWT_SECRET=STRONG)


def test_docs_enabled_override(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = _settings(monkeypatch, JWT_SECRET=STRONG, DOCS_ENABLED="true")
    assert settings.api_docs_enabled is True
    settings = _settings(
        monkeypatch, ENVIRONMENT="staging", JWT_SECRET=STRONG, DOCS_ENABLED="false"
    )
    assert settings.api_docs_enabled is False


def test_postgres_engine_options_from_config(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.db.session import _engine_options

    settings = _settings(
        monkeypatch,
        JWT_SECRET=STRONG,
        DB_POOL_SIZE="7",
        DB_CONNECT_TIMEOUT_SECONDS="3",
        DB_STATEMENT_TIMEOUT_MS="1500",
    )
    connect_args, kwargs = _engine_options("postgresql+psycopg://u:p@h/db", settings)
    assert kwargs["hide_parameters"] is True
    assert kwargs["pool_size"] == 7
    assert connect_args["connect_timeout"] == 3
    assert connect_args["options"] == "-c statement_timeout=1500"


def test_alembic_url_uses_psycopg3() -> None:
    """psycopg2 is not installed; migrations must target the psycopg (v3) driver."""
    import ast
    from pathlib import Path

    source = Path("app/db/migrations/env.py").read_text()
    tree = ast.parse(source)
    func = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_alembic_sqlalchemy_url"
    )
    namespace: dict[str, object] = {}
    exec(compile(ast.Module(body=[func], type_ignores=[]), "env.py", "exec"), namespace)
    convert = namespace["_alembic_sqlalchemy_url"]
    for url in (
        "postgresql://u:p@h/db",
        "postgres://u:p@h/db",
        "postgresql+asyncpg://u:p@h/db",
        "postgresql+psycopg2://u:p@h/db",
        "postgresql+psycopg://u:p@h/db",
    ):
        assert convert(url) == "postgresql+psycopg://u:p@h/db"
    assert "project.env" not in source


def test_cors_origins_accepts_comma_separated_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """The documented .env.example format must parse (pydantic-settings JSON-decodes lists)."""
    settings = _settings(
        monkeypatch,
        JWT_SECRET=STRONG,
        CORS_ORIGINS="http://localhost:3000, http://127.0.0.1:3000",
    )
    assert settings.cors_origins == ["http://localhost:3000", "http://127.0.0.1:3000"]
    settings = _settings(monkeypatch, JWT_SECRET=STRONG, CORS_ORIGINS='["https://a.example"]')
    assert settings.cors_origins == ["https://a.example"]
