"""SQLite engine and session helpers. The URL comes from APP_DB_URL, else data/app.db in the repo."""
from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from backend.constants import ROOT

DEFAULT_DB_PATH = ROOT / "data" / "app.db"

_engine: Engine | None = None
_factory: sessionmaker[Session] | None = None


def db_url() -> str:
    """Return the configured database URL."""
    return os.environ.get("APP_DB_URL") or f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"


def db_file() -> Path | None:
    """Return the SQLite file path, or None for non-file URLs."""
    url = db_url()
    if not url.startswith("sqlite:///") or url == "sqlite:///:memory:":
        return None
    return Path(url.removeprefix("sqlite:///"))


def get_engine() -> Engine:
    """Return the shared engine, creating it on first use."""
    global _engine, _factory
    if _engine is None:
        _engine = create_engine(db_url(), connect_args={"check_same_thread": False})
        _factory = sessionmaker(_engine, expire_on_commit=False)
    return _engine


def reset_engine() -> None:
    """Dispose the engine so the next call re-reads APP_DB_URL."""
    global _engine, _factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _factory = None


def new_session() -> Session:
    """Open a new session on the shared engine."""
    get_engine()
    assert _factory is not None
    return _factory()


def get_session() -> Iterator[Session]:
    """FastAPI dependency yielding a session."""
    with new_session() as session:
        yield session
