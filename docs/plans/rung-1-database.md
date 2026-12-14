# Rung 1 (`database`) — Implementation Plan & Architecture

> **Base Branch:** `main`  
> **Target Branch:** `database`  
> **Status:** Verified

---

## 1. Goal & Minimal Resource Scope
Add production-grade relational persistence, schema migrations, typed API contracts, and end-to-end CRUD to `fastapi-react-template` with **zero domain bloat**, while baking in PostgreSQL, Docker, and cloud safeguards upfront:

- **Minimal Resource (`items`):** `id`, `title`, `description`, `completed`, `created_at`, `updated_at`.
  - Exercises bounded strings, booleans, UTC timestamps, partial `PATCH` updates, and deterministic validation.
  - Structured so Rung 2 (`auth-mfa`) can cleanly attach `owner_id` user isolation and gate all endpoints behind an MFA-verified session.

---

## 2. Cloud & PostgreSQL Safeguards Built into Rung 1
1. **Dialect-Aware Engine (`backend/src/app/data/db.py`):**
   - Applies `connect_args={"check_same_thread": False}` only for `sqlite` URLs (auto-creating parent directories for file-backed SQLite DBs and using `StaticPool` for `:memory:`), while enabling `pool_pre_ping=True` for pooled network databases like PostgreSQL.
   - Automatically normalizes `postgres://...` and `postgresql://...` connection strings to `postgresql+psycopg://...` (`psycopg` v3).
2. **100% Portable Column Types (`backend/src/app/data/models.py`):**
   - Uses standard SQLAlchemy 2.0 `Mapped[...]` definitions (`Integer`, bounded `String(200)` / `String(1000)`, `Boolean`, `DateTime(timezone=True)`) with UTC timestamp normalization across dialects.
3. **Environment-Driven Alembic Migrations (`backend/alembic/env.py`):**
   - Resolves `DATABASE_URL` dynamically via `pydantic-settings` (never hardcoded in `alembic.ini`) and enables `render_as_batch=True` on SQLite so the same migration chain runs unmodified on SQLite and PostgreSQL.

---

## 3. Backend Architecture (Strict `AGENTS.md` Boundaries)

```mermaid
flowchart LR
    API["api/items.py + api/deps.py"] --> CORE["core/schemas.py + core/items.py"]
    API --> PROTO["data/protocols.py (ItemRepository)"]
    REPO["data/repositories.py (SqlAlchemyItemRepository)"] -.->|"implements"| PROTO
    REPO --> CORE
    REPO --> ORM["data/models.py + data/db.py"]
```

- **Dependencies (`backend/pyproject.toml`):** `sqlalchemy>=2.0.36`, `alembic>=1.14.0`, `pydantic-settings>=2.7.0`, `psycopg[binary]>=3.2.0`.
- **Pure Core (`backend/src/app/core/`):**
  - `schemas.py`: `ItemCreate`, `ItemUpdate`, and `ItemResponse` Pydantic v2 contracts.
  - `items.py`: Pure whitespace trimming and length/blank validation (`prepare_item_create`, `prepare_item_update`) with zero DB/HTTP imports.
- **Data Layer (`backend/src/app/data/` & `backend/alembic/`):**
  - `protocols.py`: `ItemRepository` (`typing.Protocol`) returning `ItemResponse` models so ORM instances never leak into `api/`.
  - `db.py`: `DatabaseSettings` (`DATABASE_URL` defaulting to `sqlite:///./.cache/app.db`), `normalize_database_url`, `create_db_engine`, and `session_scope`.
  - `models.py` & `repositories.py`: `ItemRecord` ORM mapping and `SqlAlchemyItemRepository`.
  - `alembic/versions/0001_create_items_table.py`: Initial `items` table migration.
- **FastAPI Routes (`backend/src/app/api/`):**
  - `deps.py`: `get_db_session` and `get_item_repository`.
  - `items.py`: `GET /api/v1/items`, `POST /api/v1/items`, `GET /api/v1/items/{item_id}`, `PATCH /api/v1/items/{item_id}`, `DELETE /api/v1/items/{item_id}`.

---

## 4. Frontend (`web/`)
- Added `openapi-typescript` (`npm run generate:api`) to generate `web/src/api/schema.d.ts` directly from FastAPI's `/openapi.json`.
- Created `web/src/api/client.ts` consuming `components["schemas"]` types from `schema.d.ts`.
- Extended `web/src/pages/Home.tsx` with the **Items Persistence (`/api/v1/items`)** CRUD card (create, toggle completed, inline edit, delete, and error handling).

---

## 5. Scripts, Tests & Verification
- `scripts/start.sh`: Runs `uv run alembic upgrade head` automatically before launching `uvicorn`.
- `scripts/init-project.sh`: Generalized `app` package import renaming across `backend/src/app`, `backend/tests`, and `backend/alembic`.
- `backend/tests/unit/test_items_core.py`: Pure unit tests for item validation and normalization.
- `backend/tests/integration/test_items_api.py`: Full CRUD lifecycle, validation/404 responses, real Alembic migration execution on an isolated SQLite test DB, and PostgreSQL URL normalization checks.
- `docs/manual-testing.md`: Added **Test 3 — Database Persistence & Items CRUD** (including persistence across `./scripts/stop.sh` + `./scripts/start.sh`).
