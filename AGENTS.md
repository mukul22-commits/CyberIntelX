# AGENTS.md

## Two Systems, One Repo

This repo contains **two separate applications** that must not be confused:

- **Streamlit dashboard** — the primary working system. Entry: `dashboard/app.py`. Uses SQLite (legacy) or FastAPI backend via `dashboard/api_client.py` when `MIGRATION_MODE=true`. All business logic lives in `processing/` and `collectors/`.
- **FastAPI backend** — newer API layer. Entry: `backend/app/main.py`. Uses PostgreSQL (async). Has its own `backend/requirements.txt`. Migrations via `backend/alembic/`.

They share **no code paths** at runtime. Do not import between them.

## Quick Commands

```bash
# Dashboard (primary)
pip install -r requirements.txt
python setup_project.py          # creates DBs + logs/data/reports dirs
streamlit run dashboard/app.py

# Backend API (separate venv recommended)
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload

# Backend tests
pytest backend/tests/
```

## Python Version

Python 3.11. See `runtime.txt` and `.devcontainer/devcontainer.json`.

## Database Layout

`config/settings.py` defines the SQLite paths. All `.db` files live in `database/` and are gitignored.

| File | Purpose |
|------|---------|
| `cybercrime.db` | Intelligence data (feeds, sentiment) |
| `complaints.db` | Complaints |
| `officers.db` | Officers |
| `threat_monitoring.db` | Threat monitoring |
| `users.db` | User accounts, sessions, audit |

The FastAPI backend uses PostgreSQL — a completely separate datastore.

## Dashboard Architecture

- `dashboard/app.py` adds repo root to `sys.path` at import time (line 26). Modules use flat imports like `from processing.foo import bar`.
- Pages are registered in the `PAGES` dict in `app.py`. Each module exposes a function matching its filename.
- Navigation/role routing: `dashboard/navigation.py`, `dashboard/login.py`, `dashboard/logout.py`.
- `dashboard/cyber_theme.py` — shared Plotly/Streamlit theming.

## Backend Architecture (FastAPI)

- `backend/app/main.py` — app factory, CORS, security-headers middleware, slowapi limiter + 429 handler, API prefix `/api/v1`.
- `backend/app/core/config.py` — Pydantic settings, reads `.env`.
- `backend/app/core/rate_limit.py` — slowapi `Limiter` (in-memory storage unless `RATE_LIMIT_STORAGE` set); `@limiter.limit(rate_limit("AUTH_RATE_LIMIT"))` decorators read limits per-request from settings.
- `backend/app/db/session.py` — async SQLAlchemy engine + `get_db` dependency.
- Tests override `get_db` with SQLite (`aiosqlite`) in `backend/tests/conftest.py`.
- No service-layer tests exist yet — only API-level tests.

## Frontend Architecture (React)

- `frontend/` — Vite + React + TypeScript. `npm run dev` proxies `/api` → `http://localhost:8000` (see `frontend/vite.config.ts`).
- `src/lib/api.ts` — typed API client with token injection + automatic refresh rotation; `src/lib/auth.tsx` — auth context/state.
- Pages: `src/pages/Login.tsx`, `src/pages/Dashboard.tsx` (KPI cards from `/analytics/*`), `src/pages/Cases.tsx`.
- No tests yet; build check via `npm run build` (runs `tsc -b && vite build`).

## Key Gotchas

- `database/` contains both `.py` scripts and `.db` files. The `.db` files are gitignored; the `.py` init scripts are not.
- `setup_project.py` is idempotent (uses `os.makedirs` + `CREATE TABLE IF NOT EXISTS`). Safe to re-run.
- The dashboard modifies `sys.path` — don't rely on standard package resolution when debugging imports.
- Backend uses different package versions from root `requirements.txt` (e.g., FastAPI, SQLAlchemy). Keep the two dependency files separate.
- `backend/tests/conftest.py` sets generous rate-limit env defaults (`os.environ.setdefault`) **before** importing the app — settings are read once at import via `lru_cache`. To test 429s, `monkeypatch.setenv` + `get_settings.cache_clear()` + `limiter.reset()`.
- slowapi's default 429 handler returns `{"error": ...}`, not `{"detail": ...}`.
- No linting, formatting, or type-checking config exists. No CI pipeline. If you add tooling, document it here.
- CI gate (Phase 4, task 4.13.20): `.github/workflows/ci.yml` runs the backend pytest suite (includes all ST-* security test files), `pip-audit -r backend/requirements.txt --fail-on=high`, frontend `npm run build`, and `npm audit --audit-level=high`. Both `requirements.txt` files are fully pinned (`==`), serving as the lockfile — there is no separate `requirements.lock`.
- `tests/` and `scripts/` at root are empty placeholders (`.gitkeep` only).

## Phase 5 Progress

- **5.1**: PG install blocked on UAC elevation. Bootstrap SQL ready at `backend/scripts/bootstrap.sql`.
- **5.2**: Model/alembic reconciliation complete (31 tables registered, migration 014 drift fix, alembic.ini credential removed).
- **5.3**: Legacy migration tool at `backend/scripts/migrate_legacy.py` — 7 extractors (users/sessions/audit/complaints/timeline/custody/intel), ID INT→UUID mapping, dry-run, checksum, ledger table. Run with `--dry-run` first.
- **5.4**: Scoring (`services/scoring.py`), sentiment (`services/sentiment.py`), RBAC (`db/models/rbac.py`, `alembic/015_rbac.py`, `services/rbac.py`, `core/rbac_data.py`, `core/deps.py::require_permission`). 6 roles with fine-grained permission matrix.
- **5.5**: Officers listing endpoint at `GET /cases/officers`.
- **5.6**: Dashboard API client (`dashboard/api_client.py`) + JWT login mode + MIGRATION_MODE toggle.
- **5.7**: Executive dashboard pilot migrated to API-first with legacy fallback.
- **5.8**: Validation — 197 tests pass, 31 tables registered, 15-migration chain valid, no orphans.
- **5.9**: Dashboard migration tracker at `docs/phases/PHASE_05_DASHBOARD_MIGRATION.md`.
- **Blocked**: 5.1 PG install (user must run elevated installer command).
