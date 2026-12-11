"""Integration tests for the health endpoint."""

from fastapi.testclient import TestClient

from app.api.main import app

client = TestClient(app)


def test_get_health_returns_ok() -> None:
    """Verify GET /api/v1/health returns HTTP 200 and expected schema payload."""
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "app",
        "version": "0.1.0",
    }
