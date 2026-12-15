"""Shared integration test fixtures running real Alembic migrations on isolated SQLite DBs."""

from collections.abc import Callable, Iterator
from pathlib import Path

import pyotp
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import get_db_session
from app.api.main import app
from app.data.db import create_db_engine

BACKEND_ROOT = Path(__file__).resolve().parents[2]

EnrollMfaFn = Callable[..., tuple[dict[str, str], str, list[str]]]


@pytest.fixture()
def migrated_client(tmp_path: Path) -> Iterator[TestClient]:
    """Run all Alembic migrations (`head`) on an isolated SQLite file and yield `TestClient`."""
    db_file = tmp_path / "test_app.db"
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


@pytest.fixture()
def enroll_mfa_user(migrated_client: TestClient) -> EnrollMfaFn:
    """Return a helper that registers a user and completes TOTP MFA enrollment."""

    def _enroll(
        email: str = "owner@example.com",
        password: str = "StrongPass!2026",
    ) -> tuple[dict[str, str], str, list[str]]:
        reg = migrated_client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password},
        )
        assert reg.status_code == 201
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        setup = migrated_client.post("/api/v1/auth/mfa/setup", headers=headers)
        assert setup.status_code == 200
        secret: str = setup.json()["secret"]

        code = pyotp.TOTP(secret).now()
        enabled = migrated_client.post(
            "/api/v1/auth/mfa/enable",
            headers=headers,
            json={"code": code},
        )
        assert enabled.status_code == 200
        recovery_codes: list[str] = enabled.json()["recovery_codes"]
        return headers, secret, recovery_codes

    return _enroll
