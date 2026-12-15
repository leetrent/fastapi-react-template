"""Integration tests for MFA-protected `/api/v1/items` CRUD, user isolation, and DB URLs."""

from collections.abc import Callable

from fastapi.testclient import TestClient

from app.data.db import normalize_database_url

EnrollMfaFn = Callable[..., tuple[dict[str, str], str, list[str]]]


def test_items_crud_lifecycle(
    migrated_client: TestClient,
    enroll_mfa_user: EnrollMfaFn,
) -> None:
    """Verify full Create -> List -> Get -> Patch -> Delete lifecycle for an MFA-verified user."""
    headers, _secret, _codes = enroll_mfa_user()

    initial = migrated_client.get("/api/v1/items", headers=headers)
    assert initial.status_code == 200
    assert initial.json() == []

    first_resp = migrated_client.post(
        "/api/v1/items",
        headers=headers,
        json={"title": "  Write Alembic migration  ", "description": "  Rung 2  "},
    )
    assert first_resp.status_code == 201
    first = first_resp.json()
    assert first["id"] == 1
    assert first["owner_id"] == 1
    assert first["title"] == "Write Alembic migration"
    assert first["description"] == "Rung 2"
    assert first["completed"] is False

    second_resp = migrated_client.post(
        "/api/v1/items",
        headers=headers,
        json={"title": "Sync OpenAPI types", "completed": True},
    )
    assert second_resp.status_code == 201
    second = second_resp.json()
    assert second["id"] == 2
    assert second["completed"] is True

    listed = migrated_client.get("/api/v1/items", headers=headers)
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [2, 1]

    patched = migrated_client.patch(
        f"/api/v1/items/{first['id']}",
        headers=headers,
        json={"title": "  Alembic verified  ", "completed": True},
    )
    assert patched.status_code == 200
    assert patched.json()["title"] == "Alembic verified"
    assert patched.json()["completed"] is True

    deleted = migrated_client.delete(
        f"/api/v1/items/{first['id']}",
        headers=headers,
    )
    assert deleted.status_code == 204
    assert (
        migrated_client.get(f"/api/v1/items/{first['id']}", headers=headers).status_code
        == 404
    )


def test_items_cross_user_isolation_and_validation(
    migrated_client: TestClient,
    enroll_mfa_user: EnrollMfaFn,
) -> None:
    """Verify User B cannot view, update, or delete User A's items, and 422/404 responses hold."""
    alice_headers, _, _ = enroll_mfa_user(email="alice@example.com")
    bob_headers, _, _ = enroll_mfa_user(email="bob@example.com")

    alice_item = migrated_client.post(
        "/api/v1/items",
        headers=alice_headers,
        json={"title": "Alice private item"},
    ).json()

    # Bob sees an empty list and gets 404 when targeting Alice's item ID.
    assert migrated_client.get("/api/v1/items", headers=bob_headers).json() == []
    assert (
        migrated_client.get(
            f"/api/v1/items/{alice_item['id']}",
            headers=bob_headers,
        ).status_code
        == 404
    )
    assert (
        migrated_client.patch(
            f"/api/v1/items/{alice_item['id']}",
            headers=bob_headers,
            json={"title": "Tamper"},
        ).status_code
        == 404
    )
    assert (
        migrated_client.delete(
            f"/api/v1/items/{alice_item['id']}",
            headers=bob_headers,
        ).status_code
        == 404
    )

    # Blank title validation returns 422.
    assert (
        migrated_client.post(
            "/api/v1/items",
            headers=alice_headers,
            json={"title": "   "},
        ).status_code
        == 422
    )


def test_normalize_database_url_supports_cloud_postgres_schemes() -> None:
    """Verify cloud `postgres://` and `postgresql://` URLs map to `psycopg` v3."""
    assert (
        normalize_database_url("postgres://u:p@db.internal:5432/appdb")
        == "postgresql+psycopg://u:p@db.internal:5432/appdb"
    )
    assert (
        normalize_database_url("postgresql://u:p@db.internal:5432/appdb")
        == "postgresql+psycopg://u:p@db.internal:5432/appdb"
    )
    assert (
        normalize_database_url("sqlite:///./.cache/app.db")
        == "sqlite:///./.cache/app.db"
    )
