"""Alembic migration environment."""

from logging.config import fileConfig
from pathlib import Path

from alembic import context
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine, pool

import app.models  # noqa: F401 — register metadata
from app.db.base import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _project_root() -> Path:
    """Directory that contains alembic.ini (migration package root)."""
    ini_path = config.config_file_name
    if ini_path:
        return Path(ini_path).resolve().parent
    return Path.cwd().resolve()


def _alembic_sqlalchemy_url(database_url: str) -> str:
    """Return a synchronous psycopg (v3) URL for Alembic.

    Only ``psycopg`` (v3) is installed; ``psycopg2`` is not a dependency, so plain
    ``postgresql://``, ``postgres://``, ``+psycopg2`` and ``+asyncpg`` URLs are all
    mapped onto ``postgresql+psycopg://``.
    """
    for prefix in (
        "postgresql+asyncpg://",
        "postgresql+psycopg2://",
        "postgresql://",
        "postgres://",
    ):
        if database_url.startswith(prefix):
            return "postgresql+psycopg://" + database_url[len(prefix) :]
    return database_url


class _MigrationSettings(BaseSettings):
    """Only DATABASE_URL: migrations must not depend on app runtime secrets."""

    model_config = SettingsConfigDict(extra="ignore", env_file_encoding="utf-8")

    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@127.0.0.1:5432/marketing_cal",
        validation_alias="DATABASE_URL",
    )


def _migration_database_url() -> str:
    """Load DATABASE_URL from the environment, then ``.env`` next to alembic.ini."""
    env_file = _project_root() / ".env"
    if env_file.is_file():
        settings = _MigrationSettings(_env_file=str(env_file))
    else:
        settings = _MigrationSettings()
    # Use the same DATABASE_URL as the app when it lives in AWS Secrets Manager / Vault
    # (SECRET_MANAGER_TYPE); env mode returns settings.database_url unchanged.
    from app.services.secrets_service import resolve_database_url

    url = resolve_database_url(
        settings.database_url, env_file=str(env_file) if env_file.is_file() else None
    )
    return _alembic_sqlalchemy_url(url)


def _escape_config_url(url: str) -> str:
    """ConfigParser treats % as interpolation; Alembic expects doubled percent signs."""
    return url.replace("%", "%%")


_sqlalchemy_url = _migration_database_url()
config.set_main_option("sqlalchemy.url", _escape_config_url(_sqlalchemy_url))


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = _sqlalchemy_url
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = create_engine(_sqlalchemy_url, poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()