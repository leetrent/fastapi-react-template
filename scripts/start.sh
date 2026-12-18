#!/usr/bin/env bash
# Start the FastAPI backend (:8000) and Vite frontend (:5173).
# Works natively in Git Bash / MSYS2 on Windows 11 as well as Linux / WSL / macOS.
# Usage: ./scripts/start.sh [--setup] [--reset-db]

set -euo pipefail

FORCE_SETUP=0
RESET_DB=0
for arg in "$@"; do
  case "$arg" in
    --setup)
      FORCE_SETUP=1
      ;;
    --reset-db)
      RESET_DB=1
      ;;
    *)
      echo "Unknown option: $arg" >&2
      echo "Usage: $0 [--setup] [--reset-db]" >&2
      exit 1
      ;;
  esac
done

IS_WINDOWS=0
case "${OSTYPE:-}" in
  msys*|cygwin*|win32*)
    IS_WINDOWS=1
    ;;
esac

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
BACKEND_DIR="${REPO_ROOT}/backend"
WEB_DIR="${REPO_ROOT}/web"
LOGS_DIR="${REPO_ROOT}/.logs"

BACKEND_PORT=8000
WEB_PORT=5173
BACKEND_PID_FILE="${LOGS_DIR}/backend.pid"
WEB_PID_FILE="${LOGS_DIR}/web.pid"
BACKEND_LOG="${LOGS_DIR}/backend.log"
WEB_LOG="${LOGS_DIR}/web.log"

mkdir -p "${LOGS_DIR}"

is_port_listening() {
  local port="$1"
  if [[ "${IS_WINDOWS}" -eq 1 ]]; then
    netstat.exe -ano 2>/dev/null | tr -d '\r' | awk -v p=":${port}" '
      $1 == "TCP" && $4 == "LISTENING" && substr($2, length($2) - length(p) + 1) == p {
        found = 1
        exit
      }
      END { exit !found }
    '
  elif command -v ss >/dev/null 2>&1; then
    ss -ltn "( sport = :${port} )" 2>/dev/null | grep -q ":${port}"
  elif command -v lsof >/dev/null 2>&1; then
    lsof -iTCP:"${port}" -sTCP:LISTEN -t >/dev/null 2>&1
  else
    (echo >/dev/tcp/127.0.0.1/"${port}") >/dev/null 2>&1
  fi
}

start_detached() {
  local workdir="$1"
  local logfile="$2"
  local pidfile="$3"
  shift 3

  if [[ "${IS_WINDOWS}" -eq 1 ]]; then
    (
      cd "${workdir}"
      nohup "$@" >"${logfile}" 2>&1 </dev/null &
      local msys_pid=$!
      local win_pid=""
      if [[ -r "/proc/${msys_pid}/winpid" ]]; then
        win_pid="$(tr -d '[:space:]' <"/proc/${msys_pid}/winpid" 2>/dev/null || true)"
      fi
      echo "${win_pid:-${msys_pid}}" >"${pidfile}"
    )
  elif command -v setsid >/dev/null 2>&1; then
    (
      cd "${workdir}"
      nohup setsid "$@" >"${logfile}" 2>&1 </dev/null &
      echo "$!" >"${pidfile}"
    )
  else
    (
      cd "${workdir}"
      nohup "$@" >"${logfile}" 2>&1 </dev/null &
      echo "$!" >"${pidfile}"
    )
  fi
}

if [[ "${FORCE_SETUP}" -eq 1 || ! -d "${BACKEND_DIR}/.venv" ]]; then
  echo "[setup] Syncing backend Python environment via uv..."
  (cd "${BACKEND_DIR}" && uv sync)
fi

if [[ "${FORCE_SETUP}" -eq 1 || ! -d "${WEB_DIR}/node_modules" ]]; then
  echo "[setup] Installing frontend dependencies via npm..."
  (cd "${WEB_DIR}" && npm install)
fi

if is_port_listening "${BACKEND_PORT}"; then
  echo "[backend] Port ${BACKEND_PORT} is already listening -- skipping startup."
else
  if [[ "${RESET_DB}" -eq 1 ]]; then
    echo "[db]      Removing local dev SQLite database (--reset-db)..."
    rm -f "${BACKEND_DIR}/.cache/app.db" "${REPO_ROOT}/.cache/app.db"
  fi
  echo "[db]      Applying Alembic database migrations..."
  if ! (cd "${BACKEND_DIR}" && uv run alembic upgrade head); then
    echo "" >&2
    echo "  [ERROR] Alembic database migration failed." >&2
    echo "  Tip: If you switched from another Git branch with different migrations," >&2
    echo "       reset your gitignored local dev SQLite database and retry:" >&2
    echo "         ./scripts/start.sh --reset-db" >&2
    exit 1
  fi
  echo "[backend] Starting FastAPI dev server on http://localhost:${BACKEND_PORT} ..."
  start_detached "${BACKEND_DIR}" "${BACKEND_LOG}" "${BACKEND_PID_FILE}" \
    uv run uvicorn app.api.main:app --reload --port "${BACKEND_PORT}"
fi

if is_port_listening "${WEB_PORT}"; then
  echo "[web]     Port ${WEB_PORT} is already listening -- skipping startup."
else
  echo "[web]     Starting Vite dev server on http://localhost:${WEB_PORT} ..."
  start_detached "${WEB_DIR}" "${WEB_LOG}" "${WEB_PID_FILE}" \
    npm run dev -- --port "${WEB_PORT}" --strictPort
fi

# Wait up to 20s for both ports to listen
for _ in $(seq 1 40); do
  if is_port_listening "${BACKEND_PORT}" && is_port_listening "${WEB_PORT}"; then
    break
  fi
  sleep 0.5
done

echo ""
status_code=0
if is_port_listening "${BACKEND_PORT}"; then
  echo "  Backend API : http://localhost:${BACKEND_PORT}/api/v1/health"
  echo "  Swagger UI  : http://localhost:${BACKEND_PORT}/docs"
else
  echo "  [ERROR] Backend did not start listening on port ${BACKEND_PORT}. Check ${BACKEND_LOG}" >&2
  status_code=1
fi

if is_port_listening "${WEB_PORT}"; then
  echo "  Frontend UI : http://localhost:${WEB_PORT}/"
else
  echo "  [ERROR] Frontend did not start listening on port ${WEB_PORT}. Check ${WEB_LOG}" >&2
  status_code=1
fi

echo ""
echo "  Logs        : ${BACKEND_LOG}"
echo "                ${WEB_LOG}"
echo "  Stop command: ./scripts/stop.sh"

exit "${status_code}"
