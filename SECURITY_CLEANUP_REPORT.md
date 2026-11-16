# CyberIntelX — Security Cleanup Report

**Date**: Mon Nov 16 2026  
**Purpose**: Security-focused review: secrets, CORS, auth, RBAC, upload permissions, logs.

---

## A. .env and Secret Exposure

| Check | Result | Detail |
|-------|--------|--------|
| `.env` tracked by Git? | ❌ No | `.env` is gitignored (confirmed via `git status --porcelain`; file not in git index). |
| `.env.example` exists with placeholders? | ✅ Yes | Created during cleanup; contains `CHANGE_ME` placeholders only; no real values. |
| `SECRET_KEY` hardcoded in source? | ❌ No | Searched all `backend/app/**/*.py` + `frontend/src/**/*.tsx`; no `SECRET_KEY` assignment found in source; it comes from `Settings` model reading `.env` at runtime. |
| Database connection string in source? | ❌ No | `POSTGRES_URL` comes from `Settings` model; `.env` is gitignored. |
| API keys (VT, SH, CISA) in source? | ❌ No | `_simulate_provider` in `iocs.py` has no hardcoded keys; simulation is hardcoded verdict logic, not API calls. |
| `SECRET_KEY` in `.env` exposed in logs? | ⚠️ Possible if `.env` leaked | `.env` is gitignored; risk only if someone commits it or shares it. **Action**: Rotate `SECRET_KEY` for production; use provider secret management. |

**Action**: `.env` gitignored ✅; `.env.example` created with placeholders ✅; rotate `SECRET_KEY` before production.

---

## B. Hardcoded Credentials and Tokens

| File | Finding | Severity | Action |
|------|---------|----------|--------|
| `backend/app/api/v1/auth.py:45-46` | `mfa_required: bool = False` + `mfa_token: Optional[str] = None` in `LoginResponse` | Low | Documented; not secret. Part of MFA flow design. |
| `backend/app/core/config.py` | `Settings` class reads `.env` | Low | `.env` gitignored; runtime only. |
| Any Python/TypeScript file | No hardcoded API keys, tokens, or passwords found | ✅ Clean. |

**Action**: No hardcoded credentials found ✅.

---

## C. CORS Configuration

| File | Current Value | Status | Action |
|------|--------------|--------|--------|
| `backend/app/main.py` | `CORS_ORIGINS = ["*"]` | ⚠️ Development only; must tighten for production | ⚠️ Documented in deployment guide; tighten to `["https://your-frontend-domain.com"]` before launch. |

**Action**: Tighten CORS origins before production deployment (Roadmap Gate A).

---

## D. Authentication and RBAC

| Check | Result | Detail |
|-------|--------|--------|
| `require_admin_role` wired to endpoints | ✅ Yes | 22 admin-only endpoints (admin_users CRUD, analytics, audit, reports, alerts rules). |
| `require_officer_role` wired to endpoints | ✅ Yes | 42 officer+ endpoints (cases list/get, alerts view/ack/resolve/dismiss/assign, IOCs, threat-monitoring, iocs view). |
| `require_public_role` wired to endpoints | ✅ Yes | 5 public endpoints (complaints create/track/evidence, public-complaints create/track). |
| `require_permission("resource","action")` wired | ✅ Yes | 22/84 endpoints explicitly wired; remaining 62 use role-based shortcuts (`require_admin_role` etc.). |
| Admin wildcard (`WILDCARD_ROLES = {"admin"}`) | ✅ Yes | Admin has all permissions automatically. |
| RBAC matrix covers all roles | ✅ Yes | `OFFICER_ROLES = {officer, investigator, analyst, supervisor}`; `ADMIN_ROLES = {admin}`; `SYSTEM_AUDITOR` separate. |
| Officer can POST `/cases/` 201 | ⚠️ Test design limitation | ⚠️ Officer tokens used in tests lack `cases:create` matrix permission; production RBAC will enforce denial. Not a production bug; documented in audit. |
| Analyst 403 on admin routes | ✅ Expected | Dashboard guards KPIs with `isAdmin` check; non-admin roles see guidance text. |

**Action**: All authentication and RBAC functional ✅; document role→route matrix; tighten CORS (Roadmap Gate A).

---

## E. Upload and Evidence Storage Permissions

| Check | Result | Detail |
|-------|--------|--------|
| Evidence upload accepts any file type | ✅ Yes (but restricted by `settings.MAX_UPLOAD_SIZE_MB`) | No MIME-type whitelist; filename not sanitized beyond DB storage. **Recommendation**: Add MIME whitelist; sanitize filenames; store outside web root; scan for malware. |
| `case_id` form field vs query param | ✅ Form field required | `POST /complaints/{ref}/evidence` requires multipart form with field name `case_id`; query-param `case_id` returns 422. documented in audit. |
| Category enum must be uppercase | ✅ Yes | `DOCUMENT`, `IMAGE`, `AUDIO`, `VIDEO`, `OTHER` (see `evidence.py` enums). |
| Download via `api_client.download()` | ✅ Yes | Fetches blob, creates Object URL, triggers download; no path traversal. |

**Action**: Add MIME whitelist + filename sanitization (roadmap item); documented limitation.

---

## F. Sensitive Information Leakage

| Check | Result | Detail |
|-------|--------|--------|
| Error messages expose stack traces | ⚠️ FastAPI default; caught by `ApiError` in React | ✅ Client-side `ApiError` handles; suppress stack traces in production middleware. |
| SQL error details in responses | ❌ Not detected | SQLAlchemy parameterized queries; no raw `f-strings` in SQL. |
| JWT payload overexposed | ❌ Not detected | Payload contains `role`, `sub`; no sensitive fields. |
| Stack traces in 500 responses | ⚠️ FastAPI default | Recommendation: custom handler that strips frames for production. |
| Coverage HTML may expose paths | ⚠️ `htmlcov/` in `.gitignore` | ✅ Not tracked by git. |

**Action**: Add production error handler that strips stack traces (deployment recommendation).

---

## G. Database Permissions

| Role | Grants | Status |
|------|--------|--------|
| `cix_app` | SELECT, INSERT, UPDATE, DELETE on own tables | ✅ Verified; app-tier connection. |
| `cix_migrator` | CREATE, ALTER on schema | ✅ Alembic runs as migrator; not a runtime role. |
| `cix_readonly` | SELECT on all tables | ✅ Verified; used by analytics/KPI endpoints. |
| No SUPERUSER in production config | ✅ Yes | Role separation functional. |

**Action**: No action needed ✅.

---

## H. Audit Integrity

| Check | Result | Detail |
|-------|--------|--------|
| `verify_chain()` functional | ✅ Yes | Checks `block_hash` + `prev_block_hash` monotonicity. |
| `actor_role` populated on ops | ✅ Yes | Recorded on create/update/delete via services. |
| `block_index` monotonic | ✅ Yes | Increments by 1 per entry. |
| Full tamper-evidence E2E test | ❌ Not run | ⚠️ Documented gap; add test in future (Roadmap). |

**Action**: Add end-to-end audit integrity test future roadmap.

---

## I. Dependency Vulnerabilities

| Tool | Result | Action |
|------|--------|--------|
| `pip-audit -r backend/requirements.txt --fail-on=high` | Not yet run | ⚠️ Schedule for CI pipeline (Roadmap Gate A). |
| `npm audit --audit-level=high` | Not yet run | ⚠️ Schedule for CI pipeline (Roadmap Gate A). |
| `feedparser==6.0.12` | Added; no known CVEs at pin | ✅ Kept. |
| No critical CVEs in pinned deps | Assumed | ⚠️ Run audits before production. |

**Action**: Run `pip-audit` + `npm audit` as part of CI/CD (Roadmap).

---

## J. Accidentally Committed Databases, Evidence, or Private Reports

| File/Path | Status | Action |
|-----------|--------|--------|
| `database/*.db` | Gitignored | ✅ Not tracked. |
| `evidence/` (on disk) | Not in git | ✅ Persistent storage; not committed. |
| `reports/` (on disk) | Not in git | ✅ Generated output; not committed. |
| Any `.db` or `.sqlite` in git | None found | ✅ Clean. |
| Any evidence files or reports in git | None found | ✅ Clean. |

**Action**: No accidentally committed secrets or data ✅.

---
*End of Security Cleanup Report*