# Manual Testing Guide

All commands below assume you are at the repository root in **Git Bash** (Windows 11) or **Bash** (Linux / WSL / macOS).

---

## 1. Quick Start, Stop & Automated Verification

### Start Both Dev Servers (Background)
```bash
./scripts/start.sh
```
- Automatically runs `uv sync` or `npm install` on first run if `backend/.venv` or `web/node_modules` is missing (pass `--setup` to force re-syncing dependencies).
- Automatically runs `uv run alembic upgrade head` to apply any pending database migrations (`DATABASE_URL` defaults to `sqlite:///./.cache/app.db` when unset).
- Launches FastAPI (`:8000`) and Vite (`:5173`) in the background and waits until both ports are listening.
- Writes combined server logs to `.logs/backend.log` and `.logs/web.log`:
  ```bash
  tail -f .logs/backend.log
  tail -f .logs/web.log
  ```

### Stop Both Dev Servers
```bash
./scripts/stop.sh
```
- Terminates the backend and frontend process trees and confirms ports `8000` and `5173` are closed.

### Run Automated Verification Checks
```bash
./scripts/verify.sh
```
- Runs `uv run pytest`, `uv run ruff check .`, `uv run mypy src` in `backend/`, and `npm run build` (`tsc -b && vite build`) in `web/`.

### Switching Between Git Branches (Rule of Thumb)
Because the local dev SQLite file (`backend/.cache/app.db`) is **gitignored**, switching backward or across sibling branches (for example, `auth-mfa` → `database`, or `auth-mfa` ↔ `auth-oidc`) leaves the previous branch's `alembic_version` stamp inside `app.db`, causing Alembic to report `FAILED: Can't locate revision identified by '...'`.

- **One-command reset when switching branches:**
  ```bash
  ./scripts/stop.sh
  ./scripts/start.sh --reset-db
  ```
- *(Alternative if you want to downgrade cleanly before switching branches: run `cd backend && uv run alembic downgrade 0001_create_items_table` prior to `git checkout database`.)*

---

## 2. Baseline Smoke Tests

### Test 1 — End-to-End Connectivity (Happy Path)
1. Start the stack:
   ```bash
   ./scripts/start.sh
   ```
2. Verify the backend directly:
   - **Health JSON:** http://localhost:8000/api/v1/health  
     Expected payload: `{"status":"ok","service":"app","version":"0.1.0"}`
   - **Swagger UI:** http://localhost:8000/docs  
     Expected: `app API` (`0.1.0`) listing `system`, `auth`, and `items` route groups, plus the **Authorize** button for Bearer authentication.
3. Verify the frontend via the Vite `/api` proxy:
   - Open http://localhost:5173/
   - Confirm the header badge shows green **`Backend Online (v0.1.0)`** and the connectivity card displays `status: ok`, `service: app`, `version: 0.1.0`.
   - Click **Refresh Status** and confirm it refreshes cleanly without errors.
4. Stop the stack when finished:
   ```bash
   ./scripts/stop.sh
   ```

---

### Test 2 — Backend Offline & Live Recovery Handling
Use two Git Bash tabs so you can stop and restart the backend independently while keeping Vite running:

1. Ensure both ports are clear before starting:
   ```bash
   ./scripts/stop.sh
   ```
2. **Tab 1 — Start Frontend (keep running):**
   ```bash
   cd web && npm run dev
   ```
3. **Tab 2 — Start Backend:**
   ```bash
   cd backend && uv run alembic upgrade head && uv run uvicorn app.api.main:app --reload --port 8000
   ```
4. **Confirm Online Baseline:**
   - Open http://localhost:5173/ and confirm the green **`Backend Online (v0.1.0)`** badge.
5. **Simulate Backend Outage:**
   - Press `Ctrl+C` in **Tab 2** to stop `uvicorn`.
   - Click **Refresh Status** at http://localhost:5173/.
   - **Expected:** Header badge switches to red **`Backend Offline`** and the connectivity card reports `Backend unreachable: HTTP 500 Internal Server Error` (returned by the Vite `/api` dev proxy when `:8000` refuses the connection).
6. **Verify Live Recovery:**
   - Press `↑` + `Enter` in **Tab 2** to restart `uvicorn`.
   - Click **Refresh Status** at http://localhost:5173/.
   - **Expected:** Header badge immediately recovers to green **`Backend Online (v0.1.0)`** and restores `status: ok`.
7. **Cleanup:**
   - Press `Ctrl+C` in both tabs (or run `./scripts/stop.sh` from the project root to sweep ports `8000` and `5173` clean).

---

### Test 3 — Authentication, Real TOTP MFA QR Scan & Backup Recovery Codes (`Rung 2 — auth-mfa`)
1. Start the stack:
   ```bash
   ./scripts/start.sh
   ```
2. **Sign Up & Enroll Authenticator App:**
   - Open http://localhost:5173/ and click **Create Account** in the **Authentication Required** card.
   - Enter an email (e.g., `demo@example.com`) and password (at least 8 characters, e.g., `TestPassword!123`), then click **Sign Up**.
   - Confirm the header displays `demo@example.com` with an amber **`MFA Pending`** pill and the **Enroll TOTP Multi-Factor Authentication** card appears with a QR code and Base32 manual key.
   - Open Google Authenticator, Microsoft Authenticator, 1Password, or Authy on your phone/desktop, scan the QR code, enter the 6-digit code, and click **Verify & Enable MFA**.
3. **Save Recovery Codes:**
   - Confirm **8 single-use `XXXX-XXXX` backup recovery codes** are displayed.
   - Click **Copy All Codes** and paste them somewhere temporary (e.g., Notepad) so you can test recovery login in Step 6.
   - Click **I've Saved My Recovery Codes — Continue** → confirm the header badge updates to green **`MFA Verified`** and the **Protected Items Persistence (`/api/v1/items`)** card unlocks.
4. **Verify Protected CRUD & Restart Persistence:**
   - Add an item, toggle its checkbox, and edit/save its title.
   - Restart `./scripts/stop.sh` → `./scripts/start.sh`, refresh http://localhost:5173/, and confirm your session and items persist automatically.
5. **Verify Normal Two-Factor Sign-In:**
   - Click **Log Out** in the top header.
   - Sign back in with `demo@example.com` + `TestPassword!123` → confirm the **Second-Factor Verification Required** prompt appears.
   - Enter the current 6-digit code from your authenticator app and click **Verify & Unlock** → confirm your items reappear.
6. **Verify Single-Use Backup Recovery Code (& Replay Rejection):**
   - Click **Log Out**, sign in again with email + password, and click **Use a backup recovery code instead**.
   - Paste **Recovery Code #1** from Step 3 and click **Verify & Unlock** → confirm login succeeds!
   - Click **Log Out**, sign in once more, click **Use a backup recovery code instead**, and try pasting **Recovery Code #1 a second time** → confirm it is rejected with `Invalid or already-used recovery code.`
7. *(Optional — Swagger UI Check)*:
   - Open http://localhost:8000/docs. Try `GET /api/v1/items` without authorizing → confirm `401 Unauthorized`. Click **Authorize**, paste an MFA-verified `access_token` (from `localStorage.getItem("app_session_token")` in browser DevTools or `/api/v1/auth/login` + `/api/v1/auth/mfa/verify`), and confirm `GET /api/v1/items` returns `200 OK` with your items.
8. Stop the stack when finished:
   ```bash
   ./scripts/stop.sh
   ```
