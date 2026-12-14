"""SQLAlchemy engine and session factory."""

from collections.abc import Generator

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings

_engine: Engine | None = None
_session_local: sessionmaker[Session] | None = None
_bound_url: str | None = None


def reset_engine_cache() -> None:
    """Clear cached engine (used by tests when DATABASE_URL changes)."""
    global _engine, _session_local, _bound_url
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_local = None
    _bound_url = None


def _engine_options(url: str, settings: Settings) -> tuple[dict[str, object], dict[str, object]]:
    """Return ``(connect_args, engine_kwargs)`` for the given URL."""
    connect_args: dict[str, object] = {}
    # hide_parameters: never log/echo bound values (passwords, emails) in DB errors.
    engine_kwargs: dict[str, object] = {"pool_pre_ping": True, "hide_parameters": True}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        if ":memory:" in url or url.rstrip("/").endswith(":"):
            engine_kwargs["poolclass"] = StaticPool
        return connect_args, engine_kwargs

    engine_kwargs.update(
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout_seconds,
        pool_recycle=settings.db_pool_recycle_seconds,
    )
    if url.startswith("postgresql"):
        connect_args["connect_timeout"] = settings.db_connect_timeout_seconds
        if settings.db_statement_timeout_ms > 0:
            connect_args["options"] = f"-c statement_timeout={settings.db_statement_timeout_ms}"
    return connect_args, engine_kwargs


def get_engine() -> Engine:
    """Return a cached engine for the configured database URL."""
    global _engine, _session_local, _bound_url
    settings = get_settings()
    url = settings.database_url
    if _engine is None or _bound_url != url:
        if _engine is not None:
            _engine.dispose()
        connect_args, engine_kwargs = _engine_options(url, settings)
        _engine = create_engine(url, connect_args=connect_args, **engine_kwargs)
        _bound_url = url
        _session_local = None
    return _engine


def get_session_local() -> sessionmaker[Session]:
    """Return a cached session factory bound to the current engine."""
    global _session_local
    if _session_local is None:
        _session_local = sessionmaker(
            bind=get_engine(),
            autoflush=False,
            autocommit=False,
        )
    return _session_local


def get_db() -> Generator[Session, None, None]:
    """Yield a database session for the request scope.

    Any exception escaping the request (e.g. ``IntegrityError`` from a concurrent
    duplicate insert) rolls the transaction back before the connection returns to
    the pool, so a failed flush never leaks into the next request.
    """
    db = get_session_local()()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_database_connectivity() -> bool:
    """Return True when the database accepts a simple query."""
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
