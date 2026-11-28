# CyberIntelX — Target Repository Structure

**Date**: Mon Nov 16 2026  
**Purpose**: Target structure for cleanup and restructuring

---

## Target Directory Structure

```
CyberIntelX/
│
├── .github/
│   └── workflows/
│       └── ci.yml
│
├── .gitignore
├── .env.example
├── docker-compose.yml
├── README.md
├── ARCHITECTURE.md
├── CONTRIBUTING.md
├── LICENSE
├── PROJECT_PROGRESS.md
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── v1/
│   │   │   │   ├── admin_users.py
│   │   │   ├── alerts.py
│   │   │   ├── analytics.py
│   │   │   ├── auth.py
│   │   │   ├── cases.py
│   │   │   ├── complaints.py
│   │   │   ├── complaints_internal.py
│   │   │   ├── evidence.py
│   │   │   ├── iocs.py
│   │   │   ├── intel.py
│   │   │   ├── reports.py
│   │   │   └── threat_monitoring.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── deps.py
│   │   │   ├── rbac_data.py
│   │   │   └── security.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── enums.py
│   │   │   ├── alerts.py
│   │   │   ├── audit.py
│   │   │   ├── auth_security.py
│   │   │   ├── cases.py
│   │   │   ├── complaints.py
│   │   │   ├── evidence.py
│   │   │   ├── evidence_security.py
│   │   │   ├── intel.py
│   │   │   ├── iocs.py
│   │   │   ├── rbac.py
│   │   │   ├── reports.py
│   │   │   └── users.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── alerts.py
│   │   │   ├── analytics.py
│   │   │   ├── audit.py
│   │   │   ├── auth.py
│   │   │   ├── cases.py
│   │   │   ├── complaints.py
│   │   │   ├── evidence.py
│   │   │   ├── intel.py
│   │   │   ├── iocs.py
│   │   │   ├── rbac.py
│   │   │   ├── scoring.py
│   │   │   └── sentiment.py
│   │   ├── main.py
│   │   └── db/
│   │       ├── __init__.py
│   │       ├── session.py
│   │       └── types.py
│   ├── migrations/
│   │   └── versions/
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── conftest.py
│   │   ├── test_alerts.py
│   │   ├── test_security_config.py
│   │   └── test_security_headers.py
│   ├── Dockerfile
│   └── requirements.txt
│
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── assets/
│   │   ├── components/
│   │   │   └── ui.tsx
│   │   ├── layouts/
│   │   ├── pages/
│   │   │   ├── Dashboard.tsx
│   │   │   ├── Login.tsx
│   │   │   ├── Cases.tsx
│   │   │   ├── CaseDetail.tsx
│   │   │   ├── Complaints.tsx
│   │   │   ├── ComplaintDetail.tsx
│   │   │   ├── ThreatIntel.tsx
│   │   │   ├── Iocs.tsx
│   │   │   ├── Alerts.tsx
│   │   │   ├── AdminUsers.tsx
│   │   │   ├── AuditLog.tsx
│   │   │   ├── Reports.tsx
│   │   │   ├── PublicComplaint.tsx
│   │   │   └── TrackComplaint.tsx
│   │   ├── features/
│   │   ├── hooks/
│   │   ├── lib/
│   │   │   ├── api.ts
│   │   │   ├── types.ts
│   │   │   └── auth.tsx
│   │   ├── routes/
│   │   ├── types/
│   │   └── styles/
│   │   └── App.tsx
│   ├── tests/
│   ├── package.json
│   ├── vite.config.ts
│   └── tsconfig.json
│
├── database/
│   ├── migrations/
│   │   └── versions/
│   ├── seeds/
│   └── documentation/
│
├── docs/
│   ├── architecture/
│   ├── audit/
│   ├── deployment/
│   ├── security/
│   ├── development/
│   └── user-guides/
│
├── scripts/
│   ├── setup/
│   ├── database/
│   ├── maintenance/
│   └── deployment/
│
├── deployment/
│   ├── docker/
│   │   ├── backend.Dockerfile
│   │   └── frontend.Dockerfile
│   ├── render/
│   │   └── render.yaml
│   └── vercel/
│       └── vercel.json
│
├── evidence/
├── reports/
├── logs/
│
├── .env.example
├── docker-compose.yml
├── README.md
├── ARCHITECTURE.md
├── CONTRIBUTING.md
└── PROJECT_PROGRESS.md
```

---

## Key Structure Principles

1. **One authoritative location per file type** — no duplicates
2. **Frontend/backend separation** — clear `frontend/` and `backend/` roots
3. **API routes under `backend/app/api/v1/`** — consistent organization
4. **Service layer under `backend/app/services/`** — business logic
5. **Models under `backend/app/db/models/`** — SQLAlchemy models
6. **Core logic under `backend/app/core/`** — deps, RBAC, config, security
7. **Docs under `docs/`** — categorized: architecture, audit, deployment, security, development, user-guides
8. **Deployment under `deployment/`** — Docker, Render, Vercel configs
9. **Scripts under `scripts/`** — setup, database, maintenance, deployment
10. **One `.env.example`** at root — placeholders only, no real secrets
10. **`evidence/` and `reports/`** at root — persistent storage directories

---

## Migration from Current to Target

| Current Location | Target Location | Action |
|-----------------|-----------------|--------|
| `frontend/src/lib/api.ts` | `frontend/src/lib/api.ts` | Keep (already correct) |
| `frontend/src/lib/auth.tsx` | `frontend/src/lib/auth.tsx` | Keep |
| `frontend/src/lib/types.ts` | `frontend/src/lib/types.ts` | Keep |
| `frontend/src/components/ui.tsx` | `frontend/src/components/ui.tsx` | Move/consolidate |
| `frontend/src/pages/` pages | `frontend/src/pages/` | Keep (already in target location) |
| `frontend/src/App.tsx` | `frontend/src/App.tsx` | Keep |
| `backend/app/api/v1/*.py` | `backend/app/api/v1/*.py` | Keep (already correct) |
| `backend/app/core/deps.py` | `backend/app/core/deps.py` | Keep |
| `backend/app/core/rbac_data.py` | `backend/app/core/rbac_data.py` | Keep |
| `backend/app/main.py` | `backend/app/main.py` | Keep |
| `backend/app/models/enums.py` | `backend/app/models/enums.py` | Keep |
| `backend/app/services/*.py` | `backend/app/services/*.py` | Keep |
| `backend/app/db/models/*.py` | `backend/app/db/models/*.py` | Keep |
| `backend/tests/*.py` | `backend/tests/*.py` | Keep |
| `backend/alembic/versions/` | `backend/migrations/versions/` | Rename (standardize) |
| `dashboard/` legacy pages | Isolated via `MIGRATION_MODE` | Preserve until deleted |
| `.env` | `.env.example` (placeholders) + secure secret management | Gitignored; real env external |
| `backend/alembic.ini` | Keep | Standard Alembic config |
| Root `requirements.txt` | Keep or adjust | May be redundant with `backend/requirements.txt` |
| `backend/requirements.txt` | Keep | FastAPI deps |

**Files to create**:
- `backend/Dockerfile`
- `frontend/Dockerfile`
- `docker-compose.yml`
- `.env.example` (placeholders only)
- `deployment/render/render.yaml`
- `deployment/vercel/vercel.json`
- `docs/architecture/` (reorganization)
- `docs/audit/` (reorganization)
- `docs/deployment/` (new)
- `docs/security/` (new)
- `docs/development/` (new)
- `docs/user-guides/` (new)
- `scripts/setup/`
- `scripts/database/`
- `scripts/maintenance/`
- `scripts/deployment/`
- `evidence/` directory
- `reports/` directory
- `logs/` directory

**Files/folders to preserve as-is**:
- All source code (Python + TypeScript)
- All test files
- Git history
- `.gitignore`
- `ARCHITECTURE.md`, `README.md`, `LICENSE`, `CONTRIBUTING.md`, `PROJECT_PROGRESS.md`
- `setup_project.py`
- `pyproject.toml` (if used)
- `runtime.txt`

**Files/folders to remove or relocate**:
- `CURRENT_IMPLEMENTATION_STATUS.md` — contains overstated claims (RBAC "Complete", Dashboard→FastAPI working — both false); replace with accurate status
- `docs/PRODUCTION_*` — archival; move to `docs/audit/` or assess for retention
- `__pycache__/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/` — clean up
- `node_modules/` — should be in `.gitignore` and reproducible from `package.json`/`yarn.lock`/`p-lock`
- `frontend/dist/` — generated; reproducible from `npm run build`
- `database/*.db` — gitignored; keep off-repo
- Any temporary/transient artifacts from the audit session

---
*End of Target Repository Structure*