#!/usr/bin/env bash
# Stop the FastAPI backend (:8000) and Vite frontend (:5173).
# Works natively in Git Bash / MSYS2 on Windows 11 as well as Linux / WSL / macOS.

set -euo pipefail

IS_WINDOWS=0
case "${OSTYPE:-}" in
  msys*|cygwin*|win32*)
    IS_WINDOWS=1
    ;;
esac

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
LOGS_DIR="${REPO_ROOT}/.logs"

BACKEND_PID_FILE="${LOGS_DIR}/backend.pid"
WEB_PID_FILE="${LOGS_DIR}/web.pid"
PORTS=(8000 5173)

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

stop_by_pid_file() {
  local label="$1"
  local pid_file="$2"
  [[ -f "${pid_file}" ]] || return 0

  local pid
  pid="$(tr -d '[:space:]' <"${pid_file}" || true)"
  if [[ "${pid}" =~ ^[0-9]+$ ]]; then
    if [[ "${IS_WINDOWS}" -eq 1 ]]; then
      if MSYS_NO_PATHCONV=1 tasklist.exe /FI "PID eq ${pid}" 2>/dev/null | grep -q "${pid}"; then
        echo "[${label}] Stopping process tree (PID ${pid})..."
        MSYS_NO_PATHCONV=1 taskkill.exe /PID "${pid}" /T /F >/dev/null 2>&1 || true
      fi
    elif kill -0 "${pid}" 2>/dev/null; then
      echo "[${label}] Stopping process tree (PID ${pid})..."
      kill -TERM -- "-${pid}" 2>/dev/null || {
        pkill -TERM -P "${pid}" 2>/dev/null || true
        kill -TERM "${pid}" 2>/dev/null || true
      }
      sleep 0.5
      if kill -0 "${pid}" 2>/dev/null; then
        kill -KILL -- "-${pid}" 2>/dev/null || {
          pkill -KILL -P "${pid}" 2>/dev/null || true
          kill -KILL "${pid}" 2>/dev/null || true
        }
      fi
    fi
  fi
  rm -f "${pid_file}"
}

stop_by_pid_file "backend" "${BACKEND_PID_FILE}"
stop_by_pid_file "web" "${WEB_PID_FILE}"

# Fallback: stop any remaining listener on ports 8000 / 5173
for port in "${PORTS[@]}"; do
  if is_port_listening "${port}"; then
    if [[ "${IS_WINDOWS}" -eq 1 ]]; then
      pids="$(netstat.exe -ano 2>/dev/null | tr -d '\r' | awk -v p=":${port}" '
        $1 == "TCP" && $4 == "LISTENING" && substr($2, length($2) - length(p) + 1) == p && $5 > 4 {
          print $5
        }
      ' | sort -u)"
      for pid in ${pids}; do
        echo "[port ${port}] Stopping remaining listener (PID ${pid})..."
        MSYS_NO_PATHCONV=1 taskkill.exe /PID "${pid}" /T /F >/dev/null 2>&1 || true
      done
    elif command -v lsof >/dev/null 2>&1; then
      pids="$(lsof -iTCP:"${port}" -sTCP:LISTEN -t 2>/dev/null || true)"
      for pid in ${pids}; do
        echo "[port ${port}] Stopping remaining listener (PID ${pid})..."
        kill -TERM "${pid}" 2>/dev/null || true
      done
    elif command -v fuser >/dev/null 2>&1; then
      echo "[port ${port}] Stopping remaining listener via fuser..."
      fuser -k -TERM "${port}/tcp" >/dev/null 2>&1 || true
    fi
  fi
done

sleep 0.3
still_listening=()
for port in "${PORTS[@]}"; do
  if is_port_listening "${port}"; then
    still_listening+=("${port}")
  fi
done

if (( ${#still_listening[@]} > 0 )); then
  echo "[WARN] Ports still listening: ${still_listening[*]}" >&2
  exit 1
fi

echo "Backend (:8000) and frontend (:5173) are stopped."
