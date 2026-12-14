"""Protocol interfaces isolating API and CLI layers from persistence details."""

from typing import Protocol

from app.core.schemas import ItemCreate, ItemResponse, ItemUpdate


class ItemRepository(Protocol):
    """Persistence contract for item CRUD operations."""

    def list_items(self) -> list[ItemResponse]:
        """Return all persisted items in deterministic order."""
        ...

    def get_item(self, item_id: int) -> ItemResponse | None:
        """Return a single item by primary key, or `None` when absent."""
        ...

    def create_item(self, payload: ItemCreate) -> ItemResponse:
        """Persist a new item and return its representation."""
        ...

    def update_item(self, item_id: int, payload: ItemUpdate) -> ItemResponse | None:
        """Apply partial updates to an item, or return `None` when absent."""
        ...

    def delete_item(self, item_id: int) -> bool:
        """Delete an item by primary key and return `True` if deleted."""
        ...
