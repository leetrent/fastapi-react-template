"""Pure deterministic unit tests for `app.core.items`."""

import pytest

from app.core.items import (
    normalize_description,
    normalize_title,
    prepare_item_create,
    prepare_item_update,
)
from app.core.schemas import ItemCreate, ItemUpdate


def test_normalize_title_trims_surrounding_whitespace() -> None:
    """Leading and trailing whitespace is stripped from valid titles."""
    assert normalize_title("  Configure Alembic  ") == "Configure Alembic"


@pytest.mark.parametrize("blank_value", ["", "   ", "\t\n"])
def test_normalize_title_rejects_blank_strings(blank_value: str) -> None:
    """Whitespace-only titles raise a deterministic `ValueError`."""
    with pytest.raises(ValueError, match="must not be blank"):
        normalize_title(blank_value)


def test_normalize_title_rejects_values_exceeding_max_length() -> None:
    """Titles longer than 200 characters after trimming are rejected."""
    with pytest.raises(ValueError, match="at most 200 characters"):
        normalize_title("x" * 201)


def test_normalize_description_trims_and_enforces_length() -> None:
    """Descriptions are trimmed and bounded to 1000 characters."""
    assert normalize_description("  Optional notes  ") == "Optional notes"
    with pytest.raises(ValueError, match="at most 1000 characters"):
        normalize_description("d" * 1001)


def test_prepare_item_create_returns_normalized_contract() -> None:
    """`prepare_item_create` trims string fields while preserving completion flag."""
    raw = ItemCreate(
        title="  First item  ",
        description="  Details here  ",
        completed=True,
    )
    prepared = prepare_item_create(raw)

    assert prepared.title == "First item"
    assert prepared.description == "Details here"
    assert prepared.completed is True


def test_prepare_item_update_handles_partial_fields_and_rejects_blank_title() -> None:
    """`prepare_item_update` leaves omitted fields as `None` and validates provided strings."""
    partial = prepare_item_update(ItemUpdate(completed=True))
    assert partial.title is None
    assert partial.description is None
    assert partial.completed is True

    trimmed = prepare_item_update(
        ItemUpdate(title="  Updated  ", description="  Clean  ")
    )
    assert trimmed.title == "Updated"
    assert trimmed.description == "Clean"

    with pytest.raises(ValueError, match="must not be blank"):
        prepare_item_update(ItemUpdate(title="   "))
