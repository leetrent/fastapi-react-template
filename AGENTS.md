# AGENTS.md — `app` Full-Stack Monorepo Architecture

## Project Overview
`app` is a full-stack Python + TypeScript monorepo structured around a pure deterministic Python core, a FastAPI backend, an optional direct CLI and embedded AI Copilot, and a Vite + React (TypeScript) SPA frontend.

## Repository Layout
```text
.
├── scripts/                  # Cross-platform Bash scripts (start.sh, stop.sh, verify.sh, init-project.sh)
├── backend/                  # Python 3.12+, managed exclusively with `uv`
│   ├── pyproject.toml
│   ├── src/app/
│   │   ├── core/             # Pure, deterministic domain logic & Pydantic v2 schemas
│   │   ├── data/             # External I/O, DB/cache adapters & typing.Protocol interfaces
│   │   ├── api/              # FastAPI routes + optional AI Copilot (LiteLLM tool-calling)
│   │   └── cli/              # Direct CLI calling `core/` and `data/`
│   └── tests/
│       ├── unit/             # Pure unit tests using deterministic fixtures (no network)
│       └── integration/      # FastAPI TestClient & adapter tests
├── web/                      # Vite + React + TypeScript SPA
│   ├── vite.config.ts        # Dev proxy: `/api` -> `http://localhost:8000`
│   └── src/
│       ├── api/              # Auto-generated OpenAPI types + TanStack Query hooks
│       ├── components/       # ui/, copilot/
│       └── pages/
├── docs/
│   └── manual-testing.md
└── .env.example
```

## Non-Negotiable Architectural Rules
1. **One-Way Dependency Flow:** `api/` and `cli/` import from `core/` and `data/`. Code inside `core/` must **never** import from `api/`, `cli/`, `data/`, or any database/LLM/HTTP library.
2. **Deterministic Core:** All pure domain rules, calculations, and validations live in `core/` and accept/return pure Python or Pydantic v2 types.
3. **AI Copilot Calls Core Tools:** Any LLM integration lives in `backend/src/app/api/copilot/`, routes calls through `litellm` (`LLM_MODEL` and `LLM_API_KEY` from `.env`), invokes `core/` functions via structured tool-calling, and streams responses over Server-Sent Events (SSE).
4. **Agnostic External Boundaries:**
   - **Data-Agnostic:** Define `typing.Protocol` interfaces in `data/protocols.py` and keep concrete HTTP/DB/cache implementations behind those protocols.
   - **Cloud-Agnostic:** Standard Dockerfiles and `docker-compose.yml` only (when containerization is enabled); no vendor-specific cloud glue.
5. **Single Source of Truth for Types:** Define all request/response contracts in `core/schemas.py` using Pydantic v2. Generate frontend types from FastAPI's `/openapi.json` via `openapi-typescript` rather than duplicating interfaces by hand.

## Tech Stack
- **Backend:** Python 3.12+, `uv`, FastAPI, Pydantic v2, `pytest`, `ruff`, `mypy` (strict mode), optional `litellm`.
- **Frontend:** Vite, React, TypeScript (strict mode), Tailwind CSS, TanStack Query, `shadcn/ui`, `openapi-typescript`.

## Commands & Verification
Run these from the repository root (Git Bash on Windows 11, Linux, WSL, or macOS):

- **Start / Stop dev servers:**
  - `./scripts/start.sh`
  - `./scripts/stop.sh`
- **Full verification suite (must pass before completing any task):**
  - `./scripts/verify.sh`
- **Individual manual commands:**
  - `cd backend && uv sync`
  - `cd backend && uv run pytest`
  - `cd backend && uv run ruff check . && uv run mypy src`
  - `cd backend && uv run uvicorn app.api.main:app --reload --port 8000`
  - `cd web && npm install && npm run build`
- **Sync OpenAPI types (with backend running):**
  - `cd web && npx openapi-typescript http://localhost:8000/openapi.json -o src/api/schema.d.ts`

## Coding Standards
- Prefer small, focused modules and explicit type annotations everywhere.
- Never commit secrets; keep `.env` gitignored and maintain `.env.example`.
- Write unit tests in `backend/tests/unit/` for every new domain function using deterministic test data.
