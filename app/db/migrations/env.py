"""Alembic migration environment."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool
from sqlalchemy.engine.url import make_url

from app.core.config import get_bootstrap_settings
from app.db.base import Base
from app.models import (  # noqa: F401 — register models with metadata
    Activity,
    CalendarEvent,
    CalendarNote,
    Category,
    Holiday,
    User,
)

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _sync_migration_url(database_url: str) -> str:
    """
    Normalize ``DATABASE_URL`` for Alembic's synchronous migration engine.

    SQLAlchemy 2.x treats bare ``postgresql://`` as psycopg (v3). This project
    commonly has psycopg2 installed for sync access; async drivers are converted
    to psycopg2 as well.
    """
    url = make_url(database_url)
    driver = url.drivername
    if driver in {"postgresql", "postgresql+psycopg", "postgresql+asyncpg"}:
        url = url.set(drivername="postgresql+psycopg2")
    return url.render_as_string(hide_password=False)


settings = get_bootstrap_settings()
config.set_main_option("sqlalchemy.url", _sync_migration_url(settings.database_url))


def run_migrations_offline() -> None:
    """Run migrations in offline mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in online mode."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
