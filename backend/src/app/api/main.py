"""FastAPI application entrypoint."""

from fastapi import FastAPI

from app import __version__
from app.api.auth import router as auth_router
from app.api.items import router as items_router
from app.core.schemas import HealthResponse

app = FastAPI(
    title="app API",
    version=__version__,
    description="Full-stack FastAPI + React TypeScript monorepo API.",
)

app.include_router(auth_router)
app.include_router(items_router)


@app.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
def get_health() -> HealthResponse:
    """Return current backend health status."""
    return HealthResponse(version=__version__)
