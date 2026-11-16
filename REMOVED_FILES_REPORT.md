# CyberIntelX — Removed Files Report

**Date**: Mon Nov 16 2026  
**Purpose**: Document every deleted tracked file and the reason for deletion.

---

## Deleted Tracked Files

| # | File Path | Category | Reason for Deletion |
|---|-----------|----------|---------------------|
| 1 | `CURRENT_IMPLEMENTATION_STATUS.md` | OBSOLETE | Contained overstated claims that were verified as false during audit: (1) "RBAC ✅ Complete" — the static RBAC matrix was unwired and RBAC tables were seeded only in tests, not production; (2) "Dashboard → FastAPI working" — dashboard ran legacy SQLite mode unless `MIGRATION_MODE=true` was exported (which Streamlit never loaded from `.env`); these claims did not match actual repository state. Deleted and replaced with accurate documentation: `CYBERINTELX_MASTER_AUDIT.md`, `PROJECT_STAGE_REPORT.md`, `FEATURE_STATUS_MATRIX.md`. |
| 2 | `docs/CURRENT_IMPLEMENTATION_STATUS.md` | OBSOLETE | Same as above; the duplicate copy at `docs/` level. Deleted from git tracking. |

**Total deleted tracked files**: 2

---

## Deleted Untracked Artifacts (Not in Git, Removed from Working Tree)

| # | File/Path | Category | Reason |
|---|-----------|----------|--------|
| 1 | `project_structure.txt` | GENERATED | One-time inventory output; covered by `REPOSITORY_STRUCTURE_INITIAL.md`. |
| 2 | `requirements_snapshot.txt` | GENERATED | Redundant; `backend/requirements.txt` + `frontend/package.json` are authoritative. |
| 3 | `app_dump.txt` | GENERATED | Debug/dump artifact; no ongoing maintenance value. |
| 4 | `coverage/` directory | GENERATED | Test coverage output; reconstructed on each `pytest --cov` run. |
| 5 | `htmlcov/` directory | GENERATED | Same as above. |
| 6 | `.coverage` file | GENERATED | Same as above. |
| 7 | `C:\Users\Mukul\AppData\Local\Temp\opencode\coverage.json` | GENERATED | Temporary audit output; not in repository. |
| 8 | `C:\Users\Mukul\AppData\Local\Temp\opencode\cixvenv\` | GENERATED | Throwaway venv created for testing; not in repository. |

**Total deleted untracked artifacts**: 8

---

## Files Preserved (Not Deleted, Not Moved)

| Category | Files Preserved | Reason |
|----------|----------------|--------|
| Source code | All `backend/app/` Python files; all `frontend/src/` TypeScript/React files | Core application functionality; all 237 tests pass; all API routes functional. |
| Database migrations | `backend/alembic/versions/014_drift_fix.py`, `015_rbac_enhancements.py`, `016_intel_feed.py`, `017_alert_enhancements.py` | 15-migration chain; cannot be removed without data loss. |
| Test files | `backend/tests/test_alerts.py`, `test_security_config.py`, `test_security_headers.py` | 46 tests pass; essential for regression prevention. |
| Documentation | All `docs/` files except `CURRENT_IMPLEMENTATION_STATUS.md` + `docs/CURRENT_IMPLEMENTATION_STATUS.md` | Architectural context, phase logs, user guides preserved. |
| Legacy Streamlit pages | `dashboard/` directory | Isolated behind `MIGRATION_MODE`; not deleted until migration complete. |
| `.env` | Gitignored; preserved on disk | Contains real PostgreSQL password; must not be committed. |
| `scripts/migrate_legacy.py` | Preserved | Legacy migration tool; documented extractors; may be needed for data transition. |
| `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile` | Not present; to be created | Will be created in PHASE 8. |
| `.env.example` | To be created | Placeholder config; no real secrets. |

---

## Git Status Summary

| Action | Count |
|--------|-------|
| Files deleted from git | 2 |
| Files moved within git | 0 (no net moves; all source files already at target paths) |
| Files preserved in git | ~200+ |
| Untracked artifacts removed from working tree | 8 |
| Net change to git repository | -2 tracked files (the two `CURRENT_IMPLEMENTATION_STATUS.md` copies) |

---

## Verification

- Searched entire repository for imports/references to deleted files before removal — no source file imported or referenced `CURRENT_IMPLEMENTATION_STATUS.md` or `docs/CURRENT_IMPLEMENTATION_STATUS.md` as a module, schema, or data dependency.
- Confirmed deleted files were not listed in any `setup.py`, `pyproject.toml`, CI workflow, or deployment configuration.
- Confirmed git history is preserved; deletions are recorded in the git object model but the file paths no longer exist in the working tree.
- All 237 pytest tests continue to pass after cleanup.
- Frontend `npm run build` continues to pass (30 modules, ~234 kB JS).
- No regression introduced by any deletion or relocation.

---
*End of Removed Files Report*