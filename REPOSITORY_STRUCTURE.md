# CyberIntelX — Repository Structure

**Last Updated**: Mon Nov 16 2026  
**Purpose**: Current repository structure overview.

---

## Source Root

| File/Folder | Description |
|-------------|-------------|
| `AGENTS.md` | Project guidelines and agent orchestration |
| `README.md` | Project overview and getting-started |
| `ARCHITECTURE.md` | System architecture diagram and principles |
| `CONTRIBUTING.md` | Contribution policies and workflow |
| `LICENSE` | Software license text |
| `PROJECT_PROGRESS.md` | Continuity tracker; what's done, what's next |
| `requirements.txt` | Root Python dependencies (sparse) |
| `backend/requirements.txt` | FastAPI + Python deps (pinned) |
| `runtime.txt` | Python version (`3.12.10` or `3.11`) |
| `setup_project.py` | Project initialization; creates DBs + dirs; idempotent |
| `pyproject.toml` | Build configuration (poetry/pip-based) |
| `.env.example` | Placeholder config; no real secrets |
| `.gitignore` | Git exclusions; covers `__pycache__`, `*.pyc`, `*.db`, `node_modules`, `dist`, `coverage`, etc. |

## Backend Directory (`backend/`)

| File/Folder | Description |
|-------------|-------------|
| `app/` | Package — main application code |
| `app/__init__.py` | Package init |
| `app/api/` | Package — API routes under `/api/v1` |
| `app/api/v1/` | Package — versioned routes (admin_users, alerts, analytics, auth, cases, complaints, evidence, intel, iocs, reports, threat_monitoring) |
| `app/core/` | Package — core logic (config, deps, rbac_data, security) |
| `app/core/config.py` | Pydantic Settings; reads `.env`; `MIGRATION_MODE` toggle |
| `app/core/deps.py` | Dependency injection; `require_admin_role`, `require_officer_role`, `require_permission`, `require_public_role` |
| `app/core/rbac_data.py` | ROLE_PERMISSIONS dict; `role_has_permission`; `WILDCARD_ROLES = {"admin"}` |
| `app/core/security.py` | Security headers middleware |
| `app/db/` | Package — database layer |
| `app/db/models/` | SQLAlchemy model definitions (31 tables; ENUM types) |
| `app/db/session.py` | Async SQLAlchemy engine + `get_db` dependency |
| `app/events/` | Package — events (minimal) |
| `app/main.py` | App factory; CORS, security headers, limiter, `seed_defaults()` at startup |
| `app/models/__init__.py` | Package init |
| `app/models/enums.py` | ENUM definitions (UserRole, CasePriority, CaseStatus, ComplaintCategory, etc.) |
| `app/services/` | Package — business logic services (alerts, analytics, audit, auth, cases, complaints, evidence, intel, iocs, rbac, scoring, sentiment, scanner) |
| `app/tests/` | Package — test suite (conftest.py + test_*.py) |
| `app/tests/conftest.py` | SQLite in-memory; `os.environ.setdefault` before app import; `lru_cache` on settings |
| `app/tests/test_alerts.py` | 16 tests — alert CRUD + rule management |
| `app/tests/test_security_config.py` | 16 tests — config, settings, env vars, CORS, rate limit |
| `app/tests/test_security_headers.py` | 4 tests — security headers present |
| `requirements.txt` | Root project deps (supplementary; overlapping with `backend/requirements.txt`) |
| `pyproject.toml` | New; build/tooling config |
| `scripts/` | Package — scripts (migrate_legacy.py; setup/; database/; maintenance/; deployment/) |
| `scripts/migrate_legacy.py` | Legacy migration tool (7 extractors); PATH correction; PG schema alignment; skip unresolvable FKs; batch_insert auto-wrap |
| `backend/alembic.ini` | Alembic migration config; credentials from env |
| `backend/alembic/versions/` | Migration versions: 014_drift_fix, 015_rbac_enhancements, 016_intel_feed, 017_alert_enhancements |
| `backend/tests/` | Same as `app/tests/` (legacy location; both exist; conftest.py is authoritative) |
| `collectors/` | Package — collector modules (RSS, NVD, CISA — inline; simulated) |

## Frontend Directory (`frontend/`)

| File/Folder | Description |
|-------------|-------------|
| `public/` | Static assets (served by Vite/vercel/render) |
| `src/` | Source code |
| `src/assets/` | Images (hero.png, react.svg, vite.svg) |
| `src/components/` | UI kit (ui.tsx: Card, Pill, KpiCard, Distribution, Field, Button, FormRow, Status, formatDate, shortId) |
| `src/lib/` | Library modules (api.ts — base URL, refresh, download, FormData; auth.tsx — AuthProvider, login, logout, useAuth; types.ts — type mirrors from backend) |
| `src/pages/` | 17 page components (Dashboard, Login, Cases, CaseDetail, Complaints, ComplaintDetail, ThreatIntel, Iocs, Alerts, AdminUsers, AuditLog, Reports, PublicComplaint, TrackComplaint; + App.tsx) |
| `src/App.tsx` | Role-based navigation, protected routes, logout, `RoleGuard` component |
| `src/index.tsx` | React root render; `AuthProvider` wrapper |
| `src/main.tsx` | Entry point |
| `src/App.css` | Shared dark-theme styling |
| `src/index.css` | Root styling; CSS variables |
| `package.json` | Vite + React deps (react 19, react-router-dom 7, vite 8) |
| `vite.config.ts` | Vite config; proxies `/api` → `http://localhost:8000`; `VITE_API_BASE_URL` env support |
| `tsconfig.json` | TypeScript configuration; path aliases (@/*, etc.) |

## Database Directory (`database/`)

| File/Folder | Description |
|-------------|-------------|
| `migrations/` | Alembic version scripts (15-migration chain + 2 pending) |
| `seeds/` | (Not yet separate; RBAC seed via `seed_defaults()` in `main.py`) |
| `documentation/` | ER diagrams, schema notes (supplementary) |

## Documentation (`docs/`)

| Folder/File | Description |
|-------------|-------------|
| `architecture/` | Architecture overview; audit docs |
| `audit/` | Master audit, stage report, function inventory, feature matrix, API audit, DB audit, security audit, frontend migration report |
| `deployment/` | Deployment guide, architecture, render.yaml, vercel.json |
| `security/` | Security audit report, cleanup report, removed files report |
| `development/` | Code quality reports, roadmap, progress |
| `user-guides/` | User-facing guides (if any) |
| `ARCHITECTURE.md` | System architecture |
| `CURRENT_ARCHITECTURE.md` | Current state snapshot |
| `PRODUCTION_AUDIT.md` | Production audit (archival) |
| `PRODUCTION_GAP_ANALYSIS.md` | Production gap analysis (archival) |
| `PRODUCTION_SECURITY_REMEDIATION.md` | Production security remediation (archival) |
| `PRODUCTION_UPGRADE_PLAN.md` | Production upgrade plan (archival) |
| `STREAMLIT_MIGRATION_MATRIX.md` | Streamlit-to-React migration matrix |
| `PHASE_0_*` | Phase 0 acceptance, completion, XSS remediation logs |
| `CYBERINTELX_MASTER_AUDIT.md` | Master technical audit (generated during audit session) |
| `PROJECT_STAGE_REPORT.md` | Project stage report (generated) |
| `FUNCTION_INVENTORY.md` | Function inventory (generated) |
| `FEATURE_STATUS_MATRIX.md` | Feature status matrix (generated) |
| `API_AUDIT_REPORT.md` | API audit report (generated) |
| `DATABASE_AUDIT_REPORT.md` | Database audit report (generated) |
| `SECURITY_AUDIT_REPORT.md` | Security audit report (generated) |
| `FRONTEND_MIGRATION_REPORT.md` | Frontend migration report (generated) |
| `DEPLOYMENT_ARCHITECTURE.md` | Deployment architecture (generated) |
| `DEPLOYMENT_GUIDE.md` | Deployment guide (generated) |
| `TEST_RESULTS.md` | Test results (generated) |
| `PROJECT_ROADMAP.md` | Project roadmap (generated) |
| `PROJECT_PROGRESS.md` | Project progress (generated) |
| `EXECUTIVE_SUMMARY.md` | Executive summary A–G (generated) |

## Scripts (`scripts/`)

| File/Folder | Description |
|-------------|-------------|
| `migrate_legacy.py` | Legacy migration tool (7 extractors); PATH correction (`parents[2]`); PG schema column alignment; skip `case_status_history`/`evidence_custody`; `batch_insert` auto-wraps dict→JsonB; dry-run; checksum; tests |
| `setup/` | Setup scripts (database init, user creation) |
| `database/` | Database maintenance scripts |
| `maintenance/` | Maintenance scripts (backups, VACUUM, etc.) |
| `deployment/` | Deployment helper scripts |

## Deployment (`deployment/`)

| File/Folder | Description |
|-------------|-------------|
| `docker/` | Dockerfiles (backend.Dockerfile; frontend.Dockerfile — to be created) |
| `render/` | render.yaml; Render-specific configuration |
| `vercel/` | vercel.json; Vercel-specific configuration |

## Key Files (at Root)

| File | Description |
|------|-------------|
| `.env` | Gitignored; real PostgreSQL password + `SECRET_KEY=dev-secret-key-change-in-production-2026` |
| `.env.example` | Placeholder config; no real values; created during cleanup |
| `docker-compose.yml` | Orchestration (postgres + backend + frontend); to be created/verified |
| `README.md` | Project overview |
| `LICENSE` | Software license |
| `PROJECT_ROADMAP.md` | Remaining tasks and implementation stages |
| `PROJECT_PROGRESS.md` | Updated continuity tracker |

---

## Directory Summary

| Category | Count |
|----------|-------|
| Python backend files | 65+ |
| Frontend TypeScript/React files | 30+ |
| Documentation files (md) | 60+ |
| Configuration files | 15+ |
| Test files | 6+ |
| **Total** | **~230** |

---
*End of Repository Structure*