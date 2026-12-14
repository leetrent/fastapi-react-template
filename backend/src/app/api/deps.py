"""FastAPI dependency providers wiring persistence protocols into route handlers."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.data.db import session_scope
from app.data.protocols import ItemRepository
from app.data.repositories import SqlAlchemyItemRepository


def get_db_session() -> Iterator[Session]:
    """Yield a request-scoped SQLAlchemy session."""
    yield from session_scope()


def get_item_repository(
    session: Annotated[Session, Depends(get_db_session)],
) -> ItemRepository:
    """Provide an `ItemRepository` implementation backed by SQLAlchemy."""
    return SqlAlchemyItemRepository(session)
