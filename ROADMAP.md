# ROADMAP.md — `fastapi-react-template` Reference Branches

## Purpose
Harden `fastapi-react-template` through a **progressive ladder of minimal, production-grade reference branches**. By solving and verifying database persistence, Multi-Factor Authentication (MFA), Docker + PostgreSQL containerization, and cloud deployment in isolation first, future projects created from this template can start from whichever capability rung they need without re-solving foundational infrastructure.

---

## Guiding Principles
1. **Strictly Minimal Domain Scope:** This repository contains **only** the minimal functionality required to prove and test each branch capability end-to-end — zero domain bloat.
2. **Progressive Branch Ladder:** Each branch is cut from the previous verified branch rather than isolated off `main`. Higher rungs (`docker` and `cloud-deploy`) therefore containerize and deploy a realistic, complete stack (migrations, secrets, MFA, and protected CRUD) rather than a bare `/health` endpoint.
3. **Architecture Compliance:** Every branch strictly adheres to [AGENTS.md](./AGENTS.md) — one-way dependency flow (`api/` & `cli/` → `core/` & `data/`), pure deterministic `core/` with Pydantic v2 contracts as the single source of truth, `data/` protocol boundaries, generated OpenAPI TypeScript types (`web/src/api/schema.d.ts`), and zero vendor lock-in.

---

## Progressive Branch Ladder

```text
main               (lean FastAPI + React starter)
 └── database      (+ SQLAlchemy 2.0, Alembic migrations, minimal CRUD API & UI)
      └── auth-mfa (+ Argon2 signup/login, TOTP MFA + recovery codes, protected CRUD)
           └── docker (+ multi-stage Dockerfiles + docker-compose.yml with PostgreSQL)
                └── cloud-deploy (+ deployed & verified live on a cloud provider)
```

| Rung | Branch | Base Branch | Capability Focus | Status |
| :--- | :--- | :--- | :--- | :--- |
| **0** | `main` | — | Lean Python 3.12 (`uv`/FastAPI) + React 19 (Vite/TS/Tailwind) starter & scripts | `[x]` Verified |
| **1** | `database` | `main` | SQLAlchemy 2.0, Alembic migrations, minimal CRUD API + React UI | `[x]` Verified |
| **2** | `auth-mfa` | `database` | User auth (Argon2) + TOTP MFA (QR setup, 6-digit verify, recovery codes) gating CRUD | `[ ]` Planned |
| **3** | `docker` | `auth-mfa` | Multi-stage Dockerfiles + `docker-compose.yml` with PostgreSQL | `[ ]` Planned |
| **4** | `cloud-deploy` | `docker` | Cloud provider deployment, secret/env config, and live end-to-end verification | `[ ]` Planned |

---

## Branch Specifications

### Rung 0 — `main` (Baseline Starter) `[x] Verified`
- **Scope:** Minimal `/api/v1/health` contract, generated OpenAPI frontend types, React status page, `init-project.sh` package renamer, and cross-platform `start.sh`, `stop.sh`, and `verify.sh` workflows.
- **Verification:** Fresh `git clone` from GitHub verified end-to-end via `./scripts/start.sh`, manual browser checks (`:5173` and `:8000/docs`), `./scripts/stop.sh`, and `./scripts/verify.sh`.

### Rung 1 — `database` (Database & CRUD) `[x] Verified`
- **Base:** `main`
- **Plan:** [docs/plans/rung-1-database.md](./docs/plans/rung-1-database.md)
- **Scope:**
  - SQLAlchemy 2.0 ORM + Alembic schema migrations behind `data/` repository/protocol interfaces (`DATABASE_URL` configured via `.env`, defaulting to local SQLite for zero-setup local dev while remaining 100% PostgreSQL-ready for `docker` and `cloud-deploy`).
  - Minimal CRUD resource (create, list, update, delete) with Pydantic v2 schemas in `core/schemas.py` and synced `web/src/api/schema.d.ts`.
  - Minimal React CRUD UI exercising create, read, update, and delete operations.
  - Deterministic unit and integration tests using an isolated test database fixture.

### Rung 2 — `auth-mfa` (Authentication & Multi-Factor Authentication) `[ ] Planned`
- **Base:** `database`
- **Scope:**
  - User registration and login with Argon2 password hashing and secure token/session management.
  - TOTP Multi-Factor Authentication (RFC 6238 authenticator app support: QR code provisioning, 6-digit code verification, and single-use backup recovery codes).
  - Protected CRUD endpoints and React auth/MFA workflow gating CRUD actions behind an authenticated, MFA-verified session.
  - Automated tests covering signup, login, MFA enrollment, MFA verification, recovery code usage, and unauthorized access rejection.

### Rung 3 — `docker` (Containerization & PostgreSQL Compose) `[ ] Planned`
- **Base:** `auth-mfa`
- **Scope:**
  - Cloud-agnostic multi-stage `backend/Dockerfile` and `web/Dockerfile`.
  - Root `docker-compose.yml` orchestrating PostgreSQL (health-checked + persistent volume), automated Alembic migrations, FastAPI backend, and frontend web server.
  - End-to-end container smoke tests verifying signup, TOTP MFA, and PostgreSQL persistence across container restarts.

### Rung 4 — `cloud-deploy` (Cloud Deployment & Live Testing) `[ ] Planned`
- **Base:** `docker`
- **Scope:**
  - Deploy the containerized application and PostgreSQL database to a cloud provider with HTTPS/TLS, environment secret configuration, and release-time Alembic migrations.
  - Live end-to-end verification of health, user signup/login, TOTP MFA, and CRUD persistence against the public cloud URL, documented with a repeatable deployment guide.

---

## Definition of Done (Every Branch)
Before a branch is marked `[x] Verified` and serves as the base for the next rung:
1. `./scripts/verify.sh` passes cleanly (`pytest`, `ruff check`, strict `mypy`, `tsc`, and `vite build`).
2. Frontend OpenAPI types (`web/src/api/schema.d.ts`) match FastAPI's `/openapi.json`.
3. Manual test procedures in [docs/manual-testing.md](./docs/manual-testing.md) are updated and verified live by the user.
4. `ROADMAP.md` status is updated, and all changes are committed and pushed to `origin` on GitHub.
