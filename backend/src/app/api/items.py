"""CRUD endpoints for the `/api/v1/items` resource."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.api.deps import get_item_repository
from app.core.items import prepare_item_create, prepare_item_update
from app.core.schemas import ItemCreate, ItemResponse, ItemUpdate
from app.data.protocols import ItemRepository

router = APIRouter(prefix="/api/v1/items", tags=["items"])

RepoDep = Annotated[ItemRepository, Depends(get_item_repository)]


@router.get("", response_model=list[ItemResponse])
def list_items(repo: RepoDep) -> list[ItemResponse]:
    """List all persisted items ordered newest-first."""
    return repo.list_items()


@router.post("", response_model=ItemResponse, status_code=status.HTTP_201_CREATED)
def create_item(payload: ItemCreate, repo: RepoDep) -> ItemResponse:
    """Validate and persist a new item."""
    try:
        normalized = prepare_item_create(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return repo.create_item(normalized)


@router.get("/{item_id}", response_model=ItemResponse)
def get_item(item_id: int, repo: RepoDep) -> ItemResponse:
    """Fetch a single item by ID."""
    item = repo.get_item(item_id)
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item {item_id} not found.",
        )
    return item


@router.patch("/{item_id}", response_model=ItemResponse)
def update_item(item_id: int, payload: ItemUpdate, repo: RepoDep) -> ItemResponse:
    """Partially update an existing item by ID."""
    try:
        normalized = prepare_item_update(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    updated = repo.update_item(item_id, normalized)
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item {item_id} not found.",
        )
    return updated


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(item_id: int, repo: RepoDep) -> Response:
    """Delete an item by ID."""
    deleted = repo.delete_item(item_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item {item_id} not found.",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
