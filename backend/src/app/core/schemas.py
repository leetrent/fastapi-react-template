"""Pydantic v2 request and response contracts (single source of truth)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    """Health check response payload."""

    status: Literal["ok"] = Field(default="ok", description="Service health status.")
    service: str = Field(default="app", description="Application identifier.")
    version: str = Field(default="0.1.0", description="API semantic version.")


class ItemCreate(BaseModel):
    """Payload for creating a new item."""

    title: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Short item title.",
    )
    description: str = Field(
        default="",
        max_length=1000,
        description="Optional item description.",
    )
    completed: bool = Field(
        default=False,
        description="Whether the item is completed.",
    )


class ItemUpdate(BaseModel):
    """Payload for partially updating an existing item."""

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
        description="Updated item title.",
    )
    description: str | None = Field(
        default=None,
        max_length=1000,
        description="Updated item description.",
    )
    completed: bool | None = Field(
        default=None,
        description="Updated completion status.",
    )


class ItemResponse(BaseModel):
    """Persisted item representation returned by API and repository boundaries."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Unique item identifier.")
    title: str = Field(..., description="Short item title.")
    description: str = Field(..., description="Optional item description.")
    completed: bool = Field(..., description="Whether the item is completed.")
    created_at: datetime = Field(..., description="UTC creation timestamp.")
    updated_at: datetime = Field(..., description="UTC last-modified timestamp.")
