#!/usr/bin/env bash
# Run all backend and frontend verification checks from AGENTS.md.
# Works in Git Bash / MSYS2 on Windows as well as Linux / WSL / macOS.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
BACKEND_DIR="${REPO_ROOT}/backend"
WEB_DIR="${REPO_ROOT}/web"

echo "==> [1/4] Backend tests (uv run pytest)"
(cd "${BACKEND_DIR}" && uv run pytest)

echo "==> [2/4] Backend linter (uv run ruff check .)"
(cd "${BACKEND_DIR}" && uv run ruff check .)

echo "==> [3/4] Backend typecheck (uv run mypy src)"
(cd "${BACKEND_DIR}" && uv run mypy src)

echo "==> [4/4] Frontend TypeScript + production build (npm run build)"
(cd "${WEB_DIR}" && npm run build)

echo ""
echo "All backend and frontend verification checks passed!"
