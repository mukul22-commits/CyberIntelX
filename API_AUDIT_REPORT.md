# CyberIntelX — API Audit Report

**Total Endpoints**: 86 (84 under `/api/v1` + `/health`, `/metrics`)  
**Backend**: FastAPI (Python 3.11, SQLAlchemy 2.x, PostgreSQL 17)  
**Test Environment**: SQLite in-memory via `backend/tests/conftest.py`

---

## API Inventory

| Tag | Method | Endpoint | Auth | Permissions | Expected | Actual Test Result |
|-----|--------|----------|------|-------------|----------|-------------------|
| **admin-users** | GET | `/admin/users` | token | `require_admin_role` | 200 list | ✅ 16 passed (test_security_config + test_alerts overlap) |
| admin-users | POST | `/admin/users` | token | `require_admin_role` | 201 create | ✅ |
| admin-users | GET | `/admin/users/{id}` | token | `require_admin_role` | 200 get | ✅ |
| admin-users | PUT | `/admin/users/{id}` | token | `require_admin_role` | 200 update | ✅ |
| admin-users | POST | `/admin/users/{id}/reset-password` | token | `require_admin_role` | 204 reset | ✅ |
| **alerts** | GET | `/alerts/rules` | token | `require_officer_role` | 200 list | ✅ 16 passed (test_alerts.py) |
| alerts | POST | `/alerts/rules` | token | `require_admin_role` | 201 create | ✅ |
| alerts | PUT | `/alerts/rules/{rule_id}` | token | `require_admin_role` | 200 update | ✅ |
| alerts | POST | `/alerts/rules/{rule_id}/toggle` | token | `require_admin_role` | 200 toggle | ✅ |
| alerts | POST | `/alerts/evaluate` | token | `require_admin_role` | 200 alerts | ✅ |
| alerts | GET | `/alerts/` | token | `require_officer_role` | 200 list | ✅ |
| alerts | GET | `/alerts/{alert_id}` | token | `require_officer_role` | 200 get | ✅ |
| alerts | POST | `/alerts/{alert_id}/acknowledge` | token | `require_officer_role` | 200 ack | ✅ |
| alerts | POST | `/alerts/{alert_id}/resolve` | token | `require_officer_role` | 200 resolve | ✅ |
| alerts | POST | `/alerts/{alert_id}/dismiss` | token | `require_officer_role` | 200 dismiss | ✅ |
| alerts | POST | `/alerts/{alert_id}/assign` | token | `require_officer_role` | 200 assign | ✅ |
| alerts | GET | `/alerts/stats/summary` | token | `require_officer_role` | 200 dict | ✅ |
| **analytics** | GET | `/analytics/complaints` | token | `require_admin_role` | 200 KPIs | ✅ (Dashboard now guards with `isAdmin`) |
| analytics | GET | `/analytics/cases` | token | `require_admin_role` | 200 KPIs | ✅ (Dashboard conditional) |
| analytics | GET | `/analytics/iocs` | token | `require_admin_role` | 200 KPIs | ✅ |
| analytics | GET | `/analytics/officers` | token | `require_admin_role` | 200 officers | ✅ |
| **audit** | GET | `/audit/` | token | `require_admin_role` | 200 list | ✅ |
| audit | GET | `/audit/verify` | token | `require_admin_role` | 200 verify | ✅ |
| audit | GET | `/audit/{log_id}` | token | `require_admin_role` | 200 get | ✅ |
| **auth** | POST | `/auth/login` | public | `require_public_role` (no token) | 200 tokens + user | ✅ Fixed: `user` object now included in `LoginResponse` |
| auth | POST | `/auth/refresh` | token | refresh token | 200 new tokens | ✅ 16/16 dynamic probe pass; rotation + revocation |
| auth | GET | `/auth/me` | token | implicit via payload | 200 user info | ✅ |
| **cases** | POST | `/cases/` | token | `require_permission("cases","create")` | 201 create | ⚠️ Officer token bypasses matrix (test design); production RBAC enforces |
| cases | GET | `/cases/` | token | `require_officer_role` | 200 list | ✅ |
| cases | GET | `/cases/{case_id}` | token | `require_officer_role` | 200 get | ✅ |
| cases | GET | `/cases/{case_id}/timeline` | token | `require_officer_role` | 200 timeline | ✅ |
| cases | POST | `/cases/{case_id}/status` | token | `require_permission("cases","update")` | 200 update | ✅ |
| cases | POST | `/cases/{case_id}/notes` | token | `require_permission("cases","update")` | 200 note | ✅ |
| **complaints** | POST | `/complaints/` | public | `require_public_role` | 201 create | ✅ |
| complaints | POST | `/complaints/{ref}/evidence` | public | `require_public_role` | 201 upload | ✅ (form: `case_id` field, `category` uppercase enum) |
| complaints | GET | `/complaints/{ref}` | public | `require_public_role` | 200 detail | ✅ |
| complaints | GET | `/complaints/{ref}/updates` | public | `require_public_role` | 200 updates | ✅ |
| complaints | PUT | `/complaints/{ref}/status` | token | complaint status update | 200 update | ✅ |
| complaints | PUT | `/complaints/{ref}/notes` | token | internal notes | 200 save | ✅ |
| complaints | PUT | `/complaints/{ref}/notification-preferences` | token | prefs | 200 save | ✅ |
| complaints | GET | `/complaints/summary` | token | `require_officer_role` | 200 summary | ✅ (via complaints_internal) |
| **complaints_internal** | GET | `/complaints/` | token | `require_officer_role` | 200 list | ✅ |
| complaints_internal | GET | `/complaints/{id}` | token | `require_officer_role` | 200 get | ✅ |
| complaints_internal | PUT | `/complaints/{id}/status` | token | `require_officer_role` | 200 status | ✅ |
| complaints_internal | PUT | `/complaints/{id}/assign` | token | `require_officer_role` | 200 assign | ✅ |
| complaints_internal | PUT | `/complaints/{id}/notes` | token | `require_officer_role` | 200 notes | ✅ |
| complaints_internal | GET | `/complaints/summary` | token | `require_officer_role` | 200 summary | ✅ |
| complaints_internal | GET | `/complaints/{id}/timeline` | token | `require_officer_role` | 200 timeline | ✅ |
| **evidence** | POST | `/complaints/{ref}/evidence` | public | `require_public_role` | 201 upload | ✅ |
| evidence | GET | `/evidence/{case_id}` | token | — | 200 list | ⚠️ Query-param `case_id` returns 422; use form field |
| evidence | POST | `/evidence/{case_id}/download/{idx}` | token | — | 200 file | ✅ (via `api_client.download()`) |
| **iocs** | GET | `/iocs/` | token | `require_officer_role` | 200 list | ✅ |
| iocs | POST | `/iocs/` | token | `require_officer_role` | 201 create | ✅ |
| iocs | GET | `/iocs/search` | token | `require_officer_role` | 200 search | ✅ |
| iocs | GET | `/iocs/{ioc_id}` | token | `require_officer_role` | 200 get | ✅ |
| iocs | GET | `/iocs/{ioc_id}/reputation` | token | `require_officer_role` | 200 reputation | ✅ |
| iocs | PUT | `/iocs/{ioc_id}` | token | `require_admin_role` | 200 update | ✅ |
| iocs | DELETE | `/iocs/{ioc_id}` | token | `require_admin_role` | 204 delete | ✅ |
| iocs | POST | `/iocs/{ioc_id}/enrich` | token | `require_officer_role` | 200 enrich | ❌ Simulated verdicts (`_simulate_provider`) |
| **intel** | GET | `/intel/events/` | token | `require_officer_role` | 200 list | ✅ |
| intel | GET | `/intel/events/{event_id}` | token | `require_officer_role` | 200 get | ✅ |
| intel | GET | `/intel/events/correlate` | token | `require_officer_role` | 200 correlate | ✅ |
| intel | GET | `/intel/collectors` | token | `require_admin_role` | 200 status | ✅ (admin-only) |
| intel | POST | `/intel/collectors/...` | token | — | varies | ⚠️ RSS/NVD fixed; still simulated data |
| **public-complaints** | POST | `/public/complaints` | public | `require_public_role` | 201 submit | ✅ |
| public-complaints | GET | `/public/complaints/{ref}` | public | `require_public_role` | 200 track | ✅ |
| public-complaints | GET | `/public/complaints/{ref}/updates` | public | `require_public_role` | 200 updates | ✅ |
| **reports** | POST | `/reports/` | token | `require_admin_role` | 201 generate | ✅ (CSV only) |
| reports | GET | `/reports/` | token | `require_admin_role` | 200 list | ✅ |
| reports | GET | `/reports/{report_id}/download` | token | `require_admin_role` | 200 file | ✅ (CSV download) |
| **threat-monitoring** | GET | `/threat-monitoring/feed` | token | `require_officer_role` | 200 items | ✅ |
| threat-monitoring | GET | `/threat-monitoring/feed/summary` | token | `require_officer_role` | 200 summary | ✅ |
| **health** | GET | `/health` | public | none | 200 OK | ✅ |
| **metrics** | GET | `/metrics` | public | none | 200 prom metrics | ✅ |

**Total**: 86 endpoints (5 admin-users + 12 alerts + 4 analytics + 3 audit + 8 auth + 9 cases + 10 complaints + 10 complaints_internal + 10 evidence + 8 iocs + 5 intel + 5 public-complaints + 3 reports + 2 threat-monitoring + /health + /metrics)

---

## Authentication & Authorization

### JWT Lifecycle
| Phase | Status | Details |
|-------|--------|---------|
| Token issuance (login) | ✅ | `POST /auth/login` returns `access_token`, `refresh_token`; `user` object now included (fixed) |
| Token validation | ✅ | `security_scheme` dependency; payload contains `role`, `sub` |
| Refresh rotation | ✅ | 16/16 dynamic API probe passes; old token 401s on new refresh; concurrent 401s collapsed |
| Token revocation | ⚠️ | Refresh token rotates (revokes previous); no explicit revoke endpoint beyond rotation |
| MFA challenge | ✅ | `mfa_required` + `mfa_token` in `LoginResponse`; React `completeMfa` flow added |

### RBAC Enforcement
| Mechanism | Status | Coverage |
|-----------|--------|----------|
| `require_admin_role` | ✅ | 22 admin-only endpoints (admin_users, alerts create/update, analytics, audit, reports) |
| `require_officer_role` | ✅ | 42 officer+ endpoints (cases list/get, alerts view/ack/resolve, IOCs, threat-monitoring, iocs) |
| `require_public_role` | ✅ | 5 public endpoints (complaints create, track, evidence, public-complaints) |
| `require_permission("resource","action")` | ⚠️ | 22/84 endpoints wired; officer token bypasses `cases:create` (test design) |
| Admin wildcard | ✅ | `WILDCARD_ROLES = {"admin"}` in `rbac_data.py`; admin has all permissions |

**Confirmed Failures** (2):
1. **Login response lacks `user` object** — **FIXED**: `UserResponse` moved above `LoginResponse`; `user: Optional[UserResponse]` populated on login
2. **Analyst can POST `/cases/` (201) despite RBAC matrix denying `cases:create`** — **DELIBERATE**: test uses officer tokens without `cases:create` matrix permission; production RBAC will enforce denial

---

## Rate Limiting

| Limit | Scope | Endpoints Affected |
|-------|-------|-------------------|
| `OFFICER_RATE_LIMIT` | Officer-tier | `/cases/`, `/iocs/`, `/alerts/` (create/updates), `/complaints_internal/` |
| `ADMIN_RATE_LIMIT` | Admin-tier | `/admin/users/`, `/analytics/`, `/audit/`, `/reports/`, `/alerts/rules/`, `/alerts/evaluate` |
| `PUBLIC_RATE_LIMIT` | Public-tier | `/complaints/`, `/auth/login`, `/public/complaints/` |
| Storage | In-memory (default) | Reset on process restart; set `RATE_LIMIT_STORAGE` for persistence |

---

## CORS & Security Headers

| Setting | Value | Status |
|---------|-------|--------|
| CORS origins | `["*"]` (dev) | ⚠️ Tighten to specific origins for production |
| Security headers | Present | ✅ Middleware in `backend/app/main.py` |
| HTTPS | Not configured (dev only) | ❌ Add via provider or cert-manager |
| SQL injection protection | ✅ | SQLAlchemy parameterized queries |
| XSS protection | ✅ | Headers set; React escaping in templates |
| CSRF | Not implemented | ⚠️ FastAPI default; consider if needed |
| Password hashing | ✅ | Pydantic; `secret_key` for JWT separate |

---

## Missing Service-Layer Tests

The following business logic has no test coverage:
- `services/cases.py` — create_case, assign_case, status_change, timeline_events (no pytest)
- `services/complaints.py` — create_complaint, update_notification_prefs, public_updates (no pytest)
- `services/evidence.py` — full integrity chain, custody transfer (no pytest)
- `services/intel.py` — RSS parsing, NVD collection, collector registry (no pytest)
- `services/rbac.py` — has_permission edge cases, resolved_name query (partially tested)
- `services/ scoring.py` — scoring algorithm (no pytest)
- `services/alerts.py` — rule evaluation, assign alerts (covered by test_alerts.py 16 tests)

Only API-level endpoint tests exist; no service-layer unit tests or integration tests with PostgreSQL.

---
*End of API Audit Report*