"""Database configuration, dialect-aware engine creation, and session management."""

from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

DEFAULT_SQLITE_URL = "sqlite:///./.cache/app.db"


class DatabaseSettings(BaseSettings):
    """Environment-driven database settings (12-Factor compatible)."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = DEFAULT_SQLITE_URL


def normalize_database_url(raw_url: str) -> str:
    """Normalize PostgreSQL URLs to use the SQLAlchemy `psycopg` v3 driver."""
    cleaned = raw_url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned.removeprefix("postgres://")
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned.removeprefix("postgresql://")
    return cleaned


def get_database_url() -> str:
    """Load and normalize the active `DATABASE_URL` from environment or `.env`."""
    settings = DatabaseSettings()
    return normalize_database_url(settings.database_url)


def _enable_sqlite_foreign_keys(engine: Engine) -> Engine:
    """Ensure SQLite enforces foreign keys and `ON DELETE CASCADE` like PostgreSQL."""

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def create_db_engine(database_url: str | None = None) -> Engine:
    """Create a dialect-aware SQLAlchemy 2.0 `Engine` for SQLite or PostgreSQL."""
    resolved_url = normalize_database_url(database_url or get_database_url())
    parsed = make_url(resolved_url)

    if parsed.drivername.startswith("sqlite"):
        db_path = parsed.database
        if db_path and db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
            engine = create_engine(
                resolved_url,
                connect_args={"check_same_thread": False},
            )
            return _enable_sqlite_foreign_keys(engine)
        engine = create_engine(
            resolved_url,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        return _enable_sqlite_foreign_keys(engine)

    return create_engine(resolved_url, pool_pre_ping=True)


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Return the cached default SQLAlchemy engine for the current process."""
    return create_db_engine()


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    """Return the cached SQLAlchemy `sessionmaker` bound to the default engine."""
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def session_scope() -> Iterator[Session]:
    """Yield a managed SQLAlchemy `Session` and ensure clean closure."""
    factory = get_session_factory()
    with factory() as session:
        yield session
