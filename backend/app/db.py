"""SQLAlchemy 2.x database engine, session factory, and FastAPI dependency."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    """Shared declarative base for backend metadata models."""


def normalize_database_url(database_url: str) -> str:
    """Normalize legacy Postgres URL schemes to SQLAlchemy's psycopg v3 driver.

    - ``postgres://...`` -> ``postgresql+psycopg://...``
    - ``postgresql://...`` -> ``postgresql+psycopg://...``
    - Explicit driver URLs (e.g., ``postgresql+asyncpg://...``) and SQLite URLs
      are returned unchanged.
    """
    cleaned = database_url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


def _ensure_sqlite_parent_dir(database_url: str) -> None:
    """Create the parent folder for file-backed SQLite databases if missing."""
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite":
        return
    db_path = url.database
    if not db_path or db_path == ":memory:":
        return
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)


def get_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine, configuring SQLite options only when needed."""
    normalized_url = normalize_database_url(database_url)
    is_sqlite = normalized_url.startswith("sqlite")
    if is_sqlite:
        _ensure_sqlite_parent_dir(normalized_url)
        engine = create_engine(
            normalized_url,
            connect_args={"check_same_thread": False},
            future=True,
        )

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_conn, _connection_record) -> None:
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return engine

    return create_engine(normalized_url, pool_pre_ping=True, future=True)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Return a configured SQLAlchemy 2.x session factory bound to ``engine``."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


# Default module-level engine/session factory using Settings().
def _build_default_bindings() -> tuple[Engine, sessionmaker[Session]]:
    from backend.app.config import Settings

    default_engine = get_engine(Settings().database_url)
    return default_engine, create_session_factory(default_engine)


engine, SessionLocal = _build_default_bindings()


def init_db(target_engine: Engine | None = None) -> None:
    """Create database tables if they do not already exist."""
    # Ensure model metadata is registered before create_all.
    from backend.app import models  # noqa: F401

    Base.metadata.create_all(bind=target_engine or engine)


def get_db() -> Generator[Session, None, None]:
    """Default FastAPI dependency yielding a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
