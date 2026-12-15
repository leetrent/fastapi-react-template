#!/usr/bin/env bash
# Rename the placeholder `app` package and project identifiers in a newly cloned template repo.
# Usage: ./scripts/init-project.sh <project_name>
# Example: ./scripts/init-project.sh acme_portal

set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 <project_name>" >&2
  echo "Example: $0 my_new_app" >&2
  exit 1
fi

RAW_NAME="$1"
PKG_NAME="$(echo "${RAW_NAME}" | tr '[:upper:]-' '[:lower:]_')"
SLUG_NAME="$(echo "${RAW_NAME}" | tr '[:upper:]_' '[:lower:]-')"

if [[ ! "${PKG_NAME}" =~ ^[a-z][a-z0-9_]*$ ]]; then
  echo "[ERROR] '${RAW_NAME}' cannot be converted to a valid Python package identifier ('${PKG_NAME}')." >&2
  echo "Use letters, digits, underscores, or hyphens starting with a letter." >&2
  exit 1
fi

if [[ "${PKG_NAME}" == "app" ]]; then
  echo "Project already uses placeholder package name 'app' -- nothing to rename."
  exit 0
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

if [[ ! -d "${REPO_ROOT}/backend/src/app" ]]; then
  echo "[ERROR] '${REPO_ROOT}/backend/src/app' not found (project may already be initialized)." >&2
  exit 1
fi

echo "Initializing project:"
echo "  Python package : ${PKG_NAME}"
echo "  Project slug   : ${SLUG_NAME}"

uv run --no-project python - "${REPO_ROOT}" "${PKG_NAME}" "${SLUG_NAME}" <<'PY'
from pathlib import Path
import shutil
import sys

root = Path(sys.argv[1])
pkg = sys.argv[2]
slug = sys.argv[3]

replacements: dict[str, list[tuple[str, str]]] = {
    "backend/pyproject.toml": [
        ('name = "app"', f'name = "{slug}"'),
        ('packages = ["src/app"]', f'packages = ["src/{pkg}"]'),
    ],
    "backend/src/app/core/schemas.py": [
        ('default="app"', f'default="{pkg}"'),
    ],
    "backend/src/app/core/auth.py": [
        ('issuer: str = "app"', f'issuer: str = "{pkg}"'),
    ],
    "backend/src/app/api/main.py": [
        ('title="app API"', f'title="{pkg} API"'),
    ],
    "backend/tests/integration/test_health.py": [
        ('"service": "app"', f'"service": "{pkg}"'),
    ],
    "scripts/start.sh": [
        ("uvicorn app.api.main:app", f"uvicorn {pkg}.api.main:app"),
    ],
    "web/package.json": [
        ('"name": "app-web"', f'"name": "{slug}-web"'),
    ],
    "web/index.html": [
        ("<title>app ", f"<title>{pkg} "),
    ],
    "web/src/api/client.ts": [
        ('"app_session_token"', f'"{pkg}_session_token"'),
    ],
    "web/src/pages/Home.tsx": [
        ("              app\n", f"              {pkg}\n"),
    ],
    "AGENTS.md": [
        ("`app`", f"`{pkg}`"),
        ("src/app/", f"src/{pkg}/"),
        ("uvicorn app.api.main:app", f"uvicorn {pkg}.api.main:app"),
    ],
    "docs/manual-testing.md": [
        ('"service":"app"', f'"service":"{pkg}"'),
        ("`app API`", f"`{pkg} API`"),
        ("uvicorn app.api.main:app", f"uvicorn {pkg}.api.main:app"),
    ],
}

for py_dir in ("backend/src/app", "backend/tests", "backend/alembic"):
    base = root / py_dir
    if not base.exists():
        continue
    for py_file in base.rglob("*.py"):
        text = py_file.read_text(encoding="utf-8")
        updated = (
            text.replace("from app import ", f"from {pkg} import ")
            .replace("from app.", f"from {pkg}.")
            .replace("import app.", f"import {pkg}.")
        )
        if updated != text:
            py_file.write_bytes(updated.encode("utf-8"))

for rel_path, pairs in replacements.items():
    file_path = root / rel_path
    text = file_path.read_text(encoding="utf-8")
    for old, new in pairs:
        text = text.replace(old, new)
    file_path.write_bytes(text.encode("utf-8"))

shutil.move(str(root / "backend/src/app"), str(root / f"backend/src/{pkg}"))
PY

echo "Re-syncing backend uv lockfile..."
(cd "${REPO_ROOT}/backend" && uv sync)

echo ""
echo "Project initialized as '${PKG_NAME}' (${SLUG_NAME})."
echo "Run './scripts/verify.sh' to confirm all checks pass."
