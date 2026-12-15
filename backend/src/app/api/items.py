"""Protected user-scoped CRUD endpoints for `/api/v1/items`."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.api.deps import get_item_repository, require_mfa_verified_user
from app.core.items import prepare_item_create, prepare_item_update
from app.core.schemas import ItemCreate, ItemResponse, ItemUpdate, UserResponse
from app.data.protocols import ItemRepository

router = APIRouter(prefix="/api/v1/items", tags=["items"])

RepoDep = Annotated[ItemRepository, Depends(get_item_repository)]
MfaUserDep = Annotated[UserResponse, Depends(require_mfa_verified_user)]


@router.get("", response_model=list[ItemResponse])
def list_items(current_user: MfaUserDep, repo: RepoDep) -> list[ItemResponse]:
    """List all persisted items owned by the MFA-verified user."""
    return repo.list_items(owner_id=current_user.id)


@router.post("", response_model=ItemResponse, status_code=status.HTTP_201_CREATED)
def create_item(
    payload: ItemCreate,
    current_user: MfaUserDep,
    repo: RepoDep,
) -> ItemResponse:
    """Validate and persist a new item owned by the MFA-verified user."""
    try:
        normalized = prepare_item_create(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return repo.create_item(owner_id=current_user.id, payload=normalized)


@router.get("/{item_id}", response_model=ItemResponse)
def get_item(
    item_id: int,
    current_user: MfaUserDep,
    repo: RepoDep,
) -> ItemResponse:
    """Fetch a single item owned by the MFA-verified user."""
    item = repo.get_item(owner_id=current_user.id, item_id=item_id)
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item {item_id} not found.",
        )
    return item


@router.patch("/{item_id}", response_model=ItemResponse)
def update_item(
    item_id: int,
    payload: ItemUpdate,
    current_user: MfaUserDep,
    repo: RepoDep,
) -> ItemResponse:
    """Partially update an existing item owned by the MFA-verified user."""
    try:
        normalized = prepare_item_update(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    updated = repo.update_item(
        owner_id=current_user.id,
        item_id=item_id,
        payload=normalized,
    )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item {item_id} not found.",
        )
    return updated


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(
    item_id: int,
    current_user: MfaUserDep,
    repo: RepoDep,
) -> Response:
    """Delete an item owned by the MFA-verified user."""
    deleted = repo.delete_item(owner_id=current_user.id, item_id=item_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item {item_id} not found.",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
