"""Pydantic v2 request and response contracts (single source of truth)."""

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Health check response payload."""

    status: Literal["ok"] = Field(default="ok", description="Service health status.")
    service: str = Field(default="app", description="Application identifier.")
    version: str = Field(default="0.1.0", description="API semantic version.")
