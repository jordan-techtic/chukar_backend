"""Alembic migration environment."""

from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import create_engine, pool

import app.models  # noqa: F401 — register metadata
from app.core.config import Settings, get_settings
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
    """Return a synchronous driver URL for Alembic (never asyncpg/async engine)."""
    if database_url.startswith("postgresql+asyncpg://"):
        return database_url.replace("postgresql+asyncpg://", "postgresql+psycopg2://", 1)
    if database_url.startswith("postgresql+psycopg://"):
        return database_url.replace("postgresql+psycopg://", "postgresql+psycopg2://", 1)
    if database_url.startswith("postgresql://"):
        return database_url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return database_url


def _migration_database_url() -> str:
    """Load DATABASE_URL from env files next to alembic.ini, then environment."""
    root = _project_root()
    env_files = [
        root / ".env",
        root.parent / "project.env",
    ]
    existing_files = [str(path) for path in env_files if path.is_file()]
    get_settings.cache_clear()
    settings = Settings(_env_file=tuple(existing_files)) if existing_files else Settings()
    return _alembic_sqlalchemy_url(settings.database_url)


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