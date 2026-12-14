"""Concrete SQLAlchemy repository implementations conforming to `data/protocols.py`."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.schemas import ItemCreate, ItemResponse, ItemUpdate
from app.data.models import ItemRecord


def _ensure_utc(value: datetime) -> datetime:
    """Attach UTC timezone info when a dialect (such as SQLite) returns naive datetimes."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _to_item_response(record: ItemRecord) -> ItemResponse:
    """Convert an `ItemRecord` ORM instance into a pure `ItemResponse` schema."""
    return ItemResponse(
        id=record.id,
        title=record.title,
        description=record.description,
        completed=record.completed,
        created_at=_ensure_utc(record.created_at),
        updated_at=_ensure_utc(record.updated_at),
    )


class SqlAlchemyItemRepository:
    """SQLAlchemy 2.0 repository implementing `ItemRepository`."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_items(self) -> list[ItemResponse]:
        """Return all items ordered newest-first."""
        stmt = select(ItemRecord).order_by(
            ItemRecord.created_at.desc(),
            ItemRecord.id.desc(),
        )
        records = self._session.scalars(stmt).all()
        return [_to_item_response(record) for record in records]

    def get_item(self, item_id: int) -> ItemResponse | None:
        """Fetch an item by primary key, returning `None` if not found."""
        record = self._session.get(ItemRecord, item_id)
        if record is None:
            return None
        return _to_item_response(record)

    def create_item(self, payload: ItemCreate) -> ItemResponse:
        """Insert a new item row and return its persisted schema."""
        now = datetime.now(UTC)
        record = ItemRecord(
            title=payload.title,
            description=payload.description,
            completed=payload.completed,
            created_at=now,
            updated_at=now,
        )
        self._session.add(record)
        self._session.commit()
        self._session.refresh(record)
        return _to_item_response(record)

    def update_item(self, item_id: int, payload: ItemUpdate) -> ItemResponse | None:
        """Apply partial updates to an existing item row."""
        record = self._session.get(ItemRecord, item_id)
        if record is None:
            return None

        if payload.title is not None:
            record.title = payload.title
        if payload.description is not None:
            record.description = payload.description
        if payload.completed is not None:
            record.completed = payload.completed
        record.updated_at = datetime.now(UTC)

        self._session.commit()
        self._session.refresh(record)
        return _to_item_response(record)

    def delete_item(self, item_id: int) -> bool:
        """Delete an item row by primary key if present."""
        record = self._session.get(ItemRecord, item_id)
        if record is None:
            return False

        self._session.delete(record)
        self._session.commit()
        return True
