"""Alembic migration environment driven by `DATABASE_URL`."""

from logging.config import fileConfig

from alembic import context

from app.data.db import create_db_engine, get_database_url, normalize_database_url
from app.data.models import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _resolve_url() -> str:
    """Resolve migration URL from explicit Alembic config override or `DATABASE_URL`."""
    configured = config.get_main_option("sqlalchemy.url")
    if configured:
        return normalize_database_url(configured)
    return get_database_url()


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode emitting SQL statements without connecting."""
    url = _resolve_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=url.startswith("sqlite"),
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode using a dialect-aware SQLAlchemy engine."""
    url = _resolve_url()
    connectable = create_db_engine(url)

    try:
        with connectable.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                render_as_batch=url.startswith("sqlite"),
            )

            with context.begin_transaction():
                context.run_migrations()
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
