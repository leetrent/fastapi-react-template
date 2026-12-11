# Manual Testing Guide

All commands below assume you are at the repository root in **Git Bash** (Windows 11) or **Bash** (Linux / WSL / macOS).

---

## 1. Quick Start, Stop & Automated Verification

### Start Both Dev Servers (Background)
```bash
./scripts/start.sh
```
- Automatically runs `uv sync` or `npm install` on first run if `backend/.venv` or `web/node_modules` is missing (pass `--setup` to force re-syncing dependencies).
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
     Expected: `app API` (`0.1.0`) listing `GET /api/v1/health` under `system`.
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
   cd backend && uv run uvicorn app.api.main:app --reload --port 8000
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
