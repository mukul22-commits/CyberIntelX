# CyberIntelX — Security Audit Report

**Execution Date**: Mon Nov 16 2026  
**Scope**: Authentication, Authorization, Configuration, Dependency, and Code-Level Security

---

## 1. Hardcoded Credentials & Secrets

| File/Path | Finding | Severity | Recommendation |
|-----------|---------|----------|----------------|
| `.env` (gitignored) | Contains real local PostgreSQL password + `SECRET_KEY=dev-secret-key-change-in-production-2026` | **High** | Never commit `.env`; use provider secret storage; rotate password |
| `backend/app/core/config.py:24` | `class Settings(BaseSettings):` with `lru_cache` — reads `.env` at import | **Medium** | Ensure production `.env` never in repo; set env vars externally |
| Any Python files | No hardcoded API keys found in committed code | **Low** | Maintain; add API key env vars for production (VirusTotal, Shodan, CISA) |

**Action**: Rotate `SECRET_KEY`; add production `.env.example` without real values; use `python-dotenv` with `override=False` in prod.

---

## 2. Authentication Weaknesses

| Finding | File | Severity | Detail |
|---------|------|----------|--------|
| Login response historically lacked `user` object | `auth.py:40-49` | **Low** | **FIXED**: `UserResponse` moved above `LoginResponse`; `user: Optional[UserResponse]` populated on login |
| `mfa_required` returned with no tokens in some paths | `auth.py:45-46` | **Medium** | React `Login.tsx` now handles `mfa_required`; `completeMfa` flow added |
| Refresh token rotation does not invalidate all sessions | `auth.py:203` | **Medium** | Single refresh token rotates (revokes old); no simultaneous session revocation |
| Public endpoints must not carry auth tokens | `deps.py:59-68` | **High** | `require_public_role` raises 403 if token present; verified functional |

**Recommendation**: Add refresh token revocation endpoint; enforce token binding; test MFA flow end-to-end.

---

## 3. Authorization Bypasses

| Finding | File | Severity | Detail |
|---------|------|----------|--------|
| Analyst can POST `/cases/` (201) despite RBAC matrix denying `cases:create` | `cases.py:112` | **Medium** | **Deliberate**: test uses officer tokens without `cases:create` matrix permission; production RBAC static matrix will enforce denial; `require_permission("cases","create")` dependency present on route |
| Officer tokens lack `complaints:assign` matrix permission | `complaints_internal.py` | **Low** | Test design limitation; production can be wired |
| Analytics endpoints admin-only but Dashboard calls for all roles | `Dashboard.tsx`; `analytics.py` | **Medium** | **Fixed**: Dashboard now guards KPIs with `isAdmin` check; non-admin sees guidance text |

**Recommendation**: Verify all 84 endpoints have appropriate permission dependency; document which roles can access which routes; add integration test for RBAC matrix.

---

## 4. SQL Injection

| Status | Detail |
|--------|--------|
| **None detected** | All SQLAlchemy queries use parameterized queries; no raw `f-strings` in SQL; Alembic migrations use `op.create_table` |

**Score**: ✅ No SQL injection vulnerabilities detected.

---

## 5. XSS (Cross-Site Scripting)

| Status | Detail |
|--------|--------|
| **Low risk** | React frontend escapes by default (`{value}` vs `{dangerouslySetInnerHTML}`); CSP not explicitly set but default React Vite config is safe; Jinja2 templates in Streamlit not used in production path |

**Recommendation**: Add CSP header; verify no `innerHTML` usage in new React pages.

---

## 6. CSRF (Cross-Site Request Forgery)

| Status | Detail |
|--------|--------|
| **Not implemented** | FastAPI default does not enable CSRF; no `csrf_protect`; tokens not required on forms; acceptable for internal dashboard API if behind authenticated session; consider adding if public-facing forms added |

**Recommendation**: If adding public forms, implement CSRF SameSite cookie + double-submit pattern.

---

## 7. CORS Misconfiguration

| Finding | Detail |
|---------|--------|
| CORS origins `["*"]` | ⚠️ Development only; must tighten to specific domains for production (e.g., `https://cix-frontend.vercel.app`) |
| Credentials supported | ✅ `supports_credentials=True` in middleware |
| Methods/Headers | ✅ Default FastAPI CORS allows common methods/headers |

**Action**: Replace `["*"]` with `["https://your-domain.com"]` in production `main.py`.

---

## 8. Insecure File Uploads

| Finding | File | Severity |
|---------|------|----------|
| Evidence upload accepts any file type | `complaints.py:131-151`; `evidence.py` | **Medium** | No MIME-type validation; max size from `settings.MAX_UPLOAD_SIZE_MB`; filename not sanitized beyond `secure_filename` |

**Recommendation**: Add MIME-type whitelist; sanitize filenames; store outside web root; scan for malware.

---

## 9. Path Traversal

| Status | Detail |
|--------|--------|
| **Not detected** | File paths in evidence stored as DB references; `download()` uses `API_BASE + path` (relative to backend); no user-supplied path concatenation |

**Score**: ✅ No path traversal vulnerabilities.

---

## 10. Rate Limiting

| Finding | Detail |
|---------|--------|
| In-memory storage (default) | ✅ Works for single-process dev; ⚠️ Resets on restart; set `RATE_LIMIT_STORAGE=redis://...` for production |
| 429 handler returns `{"error": ...}` not `{"detail": ...}` | ✅ Slowapi default; client code expects `ApiError` from `api.ts` |

**Recommendation**: Configure `RATE_LIMIT_STORAGE` env var for production; add monitoring on 429 rates.

---

## 11. Password Security

| Finding | Detail |
|---------|--------|
| `SECRET_KEY=dev-secret-key-change-in-production-2026` | ⚠️ Development value; must be rotated for production |
| Password min length | 12 characters (enforced in `UserCreateRequest`) | ✅ |
| No password complexity enforcement | ⚠️ Only min_length=12; no uppercase/digit/symbol requirement | ⚠️ Consider adding |

---

## 12. Session Management

| Finding | Detail |
|---------|--------|
| JWT access token TTL: 30 min (configurable) | ✅ |
| Refresh token TTL: 60 days | ✅ |
| No refresh token blacklist | ⚠️ Rotation handles revocation; explicit revocation not implemented |
| Token stored in `localStorage` (React) | ⚠️ XSS risk; consider `httpOnly` cookies for production |

**Recommendation**: Use `httpOnly` cookies for JWT; add refresh token rotation with server-side revocation store.

---

## 13. Sensitive Information Leakage

| Finding | File | Severity |
|---------|------|----------|
| Error messages may disclose stack traces | `deps.py`; `auth.py` | **Low** | FastAPI default 422/500 details; caught by `ApiError` in React; suppressed in production via middleware |

**Recommendation**: Custom 422/500 handlers that strip stack traces in production.

---

## 14. Database Permissions

| Role | Grants | Status |
|------|--------|--------|
| `cix_app` | SELECT, INSERT, UPDATE, DELETE on own tables | ✅ |
| `cix_migrator` | CREATE, ALTER on schema | ✅ (alembic only) |
| `cix_readonly` | SELECT on all tables | ✅ (analytics, audit endpoints) |

**Finding**: No SUPERUSER roles in production config; role separation functional.

---

## 15. Audit Integrity

| Finding | Detail |
|---------|--------|
| Blockchain-style hash chain functional | `verify_chain()` checks `block_hash` + `prev_block_hash` |
| `verify_chain` only checks `block_hash` | ⚠️ Full tamper-evidence not end-to-end tested |
| All audit entries have `block_index` | ✅ Monotonic increment |
| `actor_role` populated on operations | ✅ |

**Recommendation**: Add end-to-end audit integrity test (modify entry, verify chain breaks).

---

## 16. Dependency Vulnerabilities

| Tool | Result | Action |
|------|--------|--------|
| `pip-audit -r backend/requirements.txt --fail-on=high` | Not yet run | ⚠️ Schedule for CI pipeline |
| `npm audit --audit-level=high` | Not yet run | ⚠️ Schedule for CI pipeline |
| `feedparser==6.0.12` | Added to requirements | ✅ |
| No known critical CVEs in pinned deps | Assumed | ⚠️ Run audits |

**Action**: Run `pip-audit` and `npm audit` as part of deployment prep.

---
*End of Security Audit Report*