"""Integration tests for `/api/v1/items` CRUD routes, Alembic migrations, and DB URL helpers."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import get_db_session
from app.api.main import app
from app.data.db import create_db_engine, normalize_database_url

BACKEND_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def items_client(tmp_path: Path) -> Iterator[TestClient]:
    """Run real Alembic migrations on an isolated SQLite DB and yield a `TestClient`."""
    db_file = tmp_path / "test_items.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    alembic_cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    engine = create_db_engine(db_url)
    testing_session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    def _override_db_session() -> Iterator[Session]:
        with testing_session_factory() as session:
            yield session

    app.dependency_overrides[get_db_session] = _override_db_session
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_items_crud_lifecycle(items_client: TestClient) -> None:
    """Verify full Create -> List -> Get -> Patch -> Delete lifecycle."""
    initial = items_client.get("/api/v1/items")
    assert initial.status_code == 200
    assert initial.json() == []

    first_resp = items_client.post(
        "/api/v1/items",
        json={"title": "  Write Alembic migration  ", "description": "  Rung 1  "},
    )
    assert first_resp.status_code == 201
    first = first_resp.json()
    assert first["id"] == 1
    assert first["title"] == "Write Alembic migration"
    assert first["description"] == "Rung 1"
    assert first["completed"] is False
    assert first["created_at"]
    assert first["updated_at"]

    second_resp = items_client.post(
        "/api/v1/items",
        json={"title": "Sync OpenAPI types", "completed": True},
    )
    assert second_resp.status_code == 201
    second = second_resp.json()
    assert second["id"] == 2
    assert second["completed"] is True

    listed = items_client.get("/api/v1/items")
    assert listed.status_code == 200
    listed_ids = [item["id"] for item in listed.json()]
    assert listed_ids == [2, 1]

    fetched = items_client.get(f"/api/v1/items/{first['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["title"] == "Write Alembic migration"

    patched = items_client.patch(
        f"/api/v1/items/{first['id']}",
        json={"title": "  Alembic verified  ", "completed": True},
    )
    assert patched.status_code == 200
    patched_body = patched.json()
    assert patched_body["title"] == "Alembic verified"
    assert patched_body["description"] == "Rung 1"
    assert patched_body["completed"] is True

    deleted = items_client.delete(f"/api/v1/items/{first['id']}")
    assert deleted.status_code == 204

    missing_after_delete = items_client.get(f"/api/v1/items/{first['id']}")
    assert missing_after_delete.status_code == 404


def test_items_validation_and_not_found_responses(items_client: TestClient) -> None:
    """Verify HTTP 422 on whitespace-only titles and HTTP 404 on unknown IDs."""
    bad_create = items_client.post("/api/v1/items", json={"title": "   "})
    assert bad_create.status_code == 422

    created = items_client.post("/api/v1/items", json={"title": "Valid"}).json()
    bad_patch = items_client.patch(
        f"/api/v1/items/{created['id']}",
        json={"title": "   "},
    )
    assert bad_patch.status_code == 422

    assert items_client.get("/api/v1/items/9999").status_code == 404
    assert (
        items_client.patch("/api/v1/items/9999", json={"completed": True}).status_code
        == 404
    )
    assert items_client.delete("/api/v1/items/9999").status_code == 404


def test_normalize_database_url_supports_cloud_postgres_schemes() -> None:
    """Verify Heroku/cloud `postgres://` and `postgresql://` URLs map to `psycopg` v3."""
    assert (
        normalize_database_url("postgres://u:p@db.internal:5432/appdb")
        == "postgresql+psycopg://u:p@db.internal:5432/appdb"
    )
    assert (
        normalize_database_url("postgresql://u:p@db.internal:5432/appdb")
        == "postgresql+psycopg://u:p@db.internal:5432/appdb"
    )
    assert (
        normalize_database_url("postgresql+psycopg://u:p@db.internal:5432/appdb")
        == "postgresql+psycopg://u:p@db.internal:5432/appdb"
    )
    assert (
        normalize_database_url("sqlite:///./.cache/app.db")
        == "sqlite:///./.cache/app.db"
    )
