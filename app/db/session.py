"""SQLAlchemy engine and session factory."""

from collections.abc import Generator

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings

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


def get_engine() -> Engine:
    """Return a cached engine for the configured database URL."""
    global _engine, _session_local, _bound_url
    url = get_settings().database_url
    if _engine is None or _bound_url != url:
        if _engine is not None:
            _engine.dispose()
        connect_args: dict[str, object] = {}
        engine_kwargs: dict[str, object] = {"pool_pre_ping": True}
        if url.startswith("sqlite"):
            connect_args["check_same_thread"] = False
            if ":memory:" in url:
                engine_kwargs["poolclass"] = StaticPool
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
    """Yield a database session for the request scope."""
    db = get_session_local()()
    try:
        yield db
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