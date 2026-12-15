# Rung 2 (`auth-mfa`) — Implementation Plan & Architecture

> **Base Branch:** `database`  
> **Target Branch:** `auth-mfa`  
> **Status:** Verified

---

## 1. End-to-End Auth & MFA State Flow

```mermaid
flowchart LR
    A["Signed Out"] -->|"POST /auth/register"| B["Pre-MFA Session (mfa_enabled=false)"]
    B -->|"POST /auth/mfa/setup"| C["Scan QR / Manual Key"]
    C -->|"POST /auth/mfa/enable (6-digit TOTP)"| D["Save 8 Recovery Codes"]
    D --> E["MFA-Verified Session (CRUD Unlocked)"]

    A -->|"POST /auth/login"| F["Pre-MFA Session (mfa_verified=false)"]
    F -->|"POST /auth/mfa/verify (6-digit TOTP)"| E
    F -->|"POST /auth/mfa/recover (1-time code)"| E
    E -->|"POST /auth/logout"| A
```

- **Cloud & Multi-Container Ready:** Session state, MFA secrets, recovery code hashes, and item ownership live in SQLAlchemy 2.0 / Alembic tables (`DATABASE_URL`), keeping application containers stateless in memory while supporting instant server-side logout and revocation.
- **HTTP Status Gating on `/api/v1/items`:**
  - Missing, invalid, or expired bearer token → **`401 Unauthorized`**
  - Valid pre-MFA bearer token (`mfa_verified=false`) → **`403 Forbidden`** (`MFA verification required.`)
  - Authenticated & MFA-verified bearer token (`mfa_verified=true`) → **`200 / 201 / 204`** scoped strictly to `owner_id == current_user.id`

---

## 2. Backend Architecture (Strict `AGENTS.md` Boundaries)

### Dependencies (`backend/pyproject.toml`)
- `argon2-cffi>=23.1.0` — OWASP-recommended Argon2id password hashing.
- `pyotp>=2.9.0` — RFC 6238 TOTP secret generation, `otpauth://` URI provisioning, and 6-digit code verification (`valid_window=1`).

### Pure Deterministic Core (`backend/src/app/core/`)
- `schemas.py` — Single source of truth Pydantic v2 contracts:
  - `RegisterRequest`, `LoginRequest`
  - `UserResponse` (`id`, `email`, `mfa_enabled`, `created_at`)
  - `AuthSessionResponse` (`access_token`, `token_type="bearer"`, `mfa_verified`, `expires_at`, `user: UserResponse`)
  - `MfaSetupResponse` (`secret`, `otpauth_uri`)
  - `MfaVerifyRequest` (`code: str`)
  - `MfaEnableResponse` (`session: AuthSessionResponse`, `recovery_codes: list[str]`)
  - `MfaRecoveryRequest` (`recovery_code: str`)
- `auth.py` — Pure security & validation primitives (zero DB/HTTP imports):
  - Deterministic email normalization (`strip().lower()` + format validation) and password policy validation (min 8 chars).
  - Argon2id `hash_password()` / `verify_password()`.
  - TOTP `generate_totp_secret()`, `build_totp_uri()`, and `verify_totp_code()`.
  - Session bearer token generation (`secrets.token_urlsafe(32)`) + SHA-256 token hashing.
  - Single-use recovery code generation (8 readable `XXXX-XXXX` codes) + normalized SHA-256 hashing.

### Persistence & Alembic Migration (`backend/src/app/data/` & `backend/alembic/`)
- `protocols.py`:
  - `AuthRepository` protocol for user creation/lookup, TOTP enrollment, recovery code rotation/consumption, and session creation/lookup/upgrade/deletion.
  - Updated `ItemRepository` methods requiring `owner_id: int` so cross-user access is impossible at the repository boundary.
- `models.py` & `repositories.py`:
  - `UserRecord` (`users`), `UserSessionRecord` (`user_sessions`), and `MfaRecoveryCodeRecord` (`mfa_recovery_codes`).
  - `owner_id` (`ForeignKey("users.id", ondelete="CASCADE")`) on `ItemRecord` (`items`).
- `alembic/versions/0002_add_auth_mfa_and_item_owner.py`:
  - Portable SQLite + PostgreSQL migration creating the 3 auth tables and adding `owner_id` to `items` via `op.batch_alter_table("items")` (clearing any unowned pre-auth dev rows first so local upgrades succeed cleanly).

### FastAPI Routes & Swagger Security (`backend/src/app/api/`)
- `deps.py`:
  - FastAPI `HTTPBearer` security scheme (enables the **Authorize** button in Swagger UI at `/docs`).
  - `require_authenticated_session` (pre-MFA allowed) and `require_mfa_verified_user` (gates `/api/v1/items`).
- `auth.py` — Mounts `/api/v1/auth`:
  - `POST /register`, `POST /login`, `POST /logout`, `GET /me`
  - `POST /mfa/setup`, `POST /mfa/enable`, `POST /mfa/verify`, `POST /mfa/recover`
- `items.py` & `main.py`:
  - Requires `require_mfa_verified_user` on all 5 item routes and passes `current_user.id` as `owner_id`.

---

## 3. Frontend (`web/`)
- Add `qrcode.react` to `web/package.json` and regenerate `web/src/api/schema.d.ts` from `/openapi.json`.
- Extend `web/src/api/client.ts` with bearer token attachment (`localStorage` persistence across refreshes) and typed `/api/v1/auth/*` calls.
- Update `web/src/pages/Home.tsx` with a 4-stage workflow below the Health card:
  1. **Sign In / Create Account** card.
  2. **TOTP Enrollment** card (`<QRCodeSVG />`, copyable Base32 key, 6-digit verification input) followed by a **One-Time Recovery Codes** confirmation panel.
  3. **Second-Factor Verification** card (6-digit authenticator code with a one-click toggle to enter a backup recovery code).
  4. **Protected Items CRUD** card (with active user email + **Log Out** button).

---

## 4. Verification & Definition of Done
- `backend/tests/unit/test_auth_core.py`: Pure unit tests for Argon2id, email/password rules, RFC 6238 TOTP, recovery codes, and token hashing.
- `backend/tests/integration/test_auth_mfa_api.py` + updated `test_items_api.py`:
  - `401` unauthenticated & `403` pre-MFA rejection on `/api/v1/items`.
  - Full signup → MFA setup/enable → CRUD → logout → login → TOTP verify.
  - Recovery code login + single-use enforcement (second use rejected).
  - Cross-user item isolation (User A cannot see/modify/delete User B's items).
- `docs/manual-testing.md`: Add **Test 4 — Auth, Authenticator App QR Scan & Recovery Codes**, and pass `./scripts/verify.sh`.
