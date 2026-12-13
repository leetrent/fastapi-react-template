# `fastapi-react-template`

A lean, strongly typed full-stack monorepo starter built with **Python 3.12 (`uv` + FastAPI + Pydantic v2)** and **React 19 (Vite + strict TypeScript + Tailwind CSS)**.

---

## Creating a New Project from This Template

### Via GitHub UI
1. Click **Use this template → Create a new repository**.
2. *(Optional)* Check **Include all branches** if you want access to the progressive reference branches (`database` → `auth-mfa` → `docker` → `cloud-deploy`; see [ROADMAP.md](./ROADMAP.md)) so you can start from whichever capability rung your new project needs.
3. Clone your new repository and rename the placeholder `app` package:
   ```bash
   ./scripts/init-project.sh my_new_app
   ```

### Via GitHub CLI (`gh`)
```bash
gh repo create my-new-app --template leetrent/fastapi-react-template --private --include-all-branches --clone
cd my-new-app
./scripts/init-project.sh my_new_app
```

---

## Daily Development Commands (Git Bash on Windows 11 / Linux / macOS)

```bash
./scripts/start.sh      # Start FastAPI (:8000) + Vite (:5173) in background (auto-installs deps on first run)
./scripts/stop.sh       # Stop both dev server process trees cleanly
./scripts/verify.sh     # Run pytest, ruff, strict mypy, and tsc + vite production build
```

- **Frontend UI:** http://localhost:5173/
- **Backend Health:** http://localhost:8000/api/v1/health
- **Swagger OpenAPI Docs:** http://localhost:8000/docs

---

## Repository Layout

```text
.
├── AGENTS.md                 # Architectural rules & coding standards for developers and AI agents
├── ROADMAP.md                # Progressive branch ladder & capability roadmap
├── .env.example              # Non-secret environment variable template
├── scripts/
│   ├── init-project.sh       # One-command package renamer (`app` -> `<your_package>`)
│   ├── start.sh              # Cross-platform background dev server launcher
│   ├── stop.sh               # Cross-platform dev server stopper
│   └── verify.sh             # Full backend + frontend verification suite
├── backend/                  # Python 3.12+, managed exclusively with `uv`
│   ├── pyproject.toml
│   ├── src/app/
│   │   ├── core/             # Pure deterministic domain logic & Pydantic v2 schemas
│   │   ├── data/             # External data protocols, repositories, and cache/DB adapters
│   │   ├── api/              # FastAPI routes + optional AI Copilot (`api/copilot/`)
│   │   └── cli/              # Direct CLI calling `core/` and `data/`
│   └── tests/
│       ├── unit/             # Pure unit tests (no network)
│       └── integration/      # FastAPI TestClient & adapter tests
├── web/                      # Vite + React + TypeScript (strict) + Tailwind CSS SPA
│   ├── vite.config.ts        # Dev proxy: `/api` -> `http://localhost:8000`
│   └── src/
│       ├── api/              # Generated OpenAPI types (`schema.d.ts`) + TanStack Query hooks
│       ├── components/       # UI & copilot components
│       └── pages/            # Route/page views
└── docs/
    └── manual-testing.md     # Manual smoke-test and failure/recovery checklist
```
