"""Pure deterministic domain validation and normalization for items."""

from app.core.schemas import ItemCreate, ItemUpdate


def normalize_title(raw_title: str) -> str:
    """Trim surrounding whitespace and reject blank item titles."""
    cleaned = raw_title.strip()
    if not cleaned:
        raise ValueError("Item title must not be blank.")
    if len(cleaned) > 200:
        raise ValueError("Item title must be at most 200 characters.")
    return cleaned


def normalize_description(raw_description: str) -> str:
    """Trim surrounding whitespace and enforce description length bounds."""
    cleaned = raw_description.strip()
    if len(cleaned) > 1000:
        raise ValueError("Item description must be at most 1000 characters.")
    return cleaned


def prepare_item_create(payload: ItemCreate) -> ItemCreate:
    """Return a normalized `ItemCreate` contract ready for persistence."""
    return ItemCreate(
        title=normalize_title(payload.title),
        description=normalize_description(payload.description),
        completed=payload.completed,
    )


def prepare_item_update(payload: ItemUpdate) -> ItemUpdate:
    """Return a normalized `ItemUpdate` contract ready for partial persistence."""
    title = normalize_title(payload.title) if payload.title is not None else None
    description = (
        normalize_description(payload.description)
        if payload.description is not None
        else None
    )
    return ItemUpdate(
        title=title,
        description=description,
        completed=payload.completed,
    )
