"""FastAPI application entrypoint."""

from fastapi import FastAPI

from app import __version__
from app.core.schemas import HealthResponse

app = FastAPI(
    title="app API",
    version=__version__,
    description="Full-stack FastAPI + React TypeScript monorepo API.",
)


@app.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
def get_health() -> HealthResponse:
    """Return current backend health status."""
    return HealthResponse(version=__version__)
