# Phase 5 — Backend, Database & Core Service Migration: Readiness Report

Status: **IN PROGRESS — 5.1–5.9 complete, PG running + data migrated, remaining: dashboard page migration + final commit**
Date: 2026-08-20 (updated 2026-08-21)
Scope: controlled migration toward `Streamlit → FastAPI → Service Layer → PostgreSQL → Workers/Collectors`

---

## A. Phase 5 Readiness Report

### A.1 What Phase 4 actually implemented (verified)

| Area | Implemented | Verified by |
|------|-------------|-------------|
| Config fail-closed | `SECRET_KEY`/`DATABASE_URL`/`DATABASE_URL_SYNC` required; `DB_SSL=require` + `ADMIN_PASSWORD` enforced in production; `redacted_summary()` | `test_security_config.py` (7 tests) |
| Login lockout + backoff | `failed_login_count`, `locked_until`, exponential backoff (5/15/60 min), `security_events` rows | `test_auth_security.py` (7) |
| TOTP MFA | enroll/confirm/disable/verify, `mfa_secrets`, counter check | `test_auth_security.py` |
| Token-version revocation | `users.token_version`, checked per authenticated request; legacy tokens without `ver` pass during grace | `test_auth_security.py`, `test_admin_users.py` |
| Evidence custody/access | `evidence_access`, `evidence_custody`, `evidence_examinations`, evidence numbers `EV-YYYY-NNNNNN`, sha256 re-verify on download (409 + DENIED row) | `test_evidence_security.py` (6) |
| Upload security | magic-byte + extension allowlist (always-on, 415), ClamAV INSTREAM fail-open (PENDING_SCAN) | `test_file_security.py` (9) |
| Dependency remediation | `backend/requirements.txt` fully pinned; `python-jose` → `PyJWT[crypto]`; root `requirements.txt` cleaned; pip-audit clean on both files | CI gate |
| Audit extensions + request correlation | `audit_logs.result/severity/retention_expires_at`, hash-chain extended; `X-Request-ID` middleware; `security_events.request_id`; migration `013` | `test_observability.py` (5) |
| CI gate | `.github/workflows/ci.yml` (pytest, pip-audit, frontend build/audit) | verified locally |
| RBAC permission registry (4.13.8) | **NOT implemented** — design analyzed, no code written (pivot to Phase 5) | — |
| User lifecycle (4.13.9), JWT hardening (4.13.15), DB roles/TLS (4.13.11), at-rest encryption (4.13.12), backup/DR (4.13.13), error handler (4.13.14) | **NOT implemented** | — |

**Working tree:** the entire Phase 3 + Phase 4 implementation (backend app, migrations `001`–`013`, services, 160 tests) is **UNCOMMITTED** (21 modified files, 590 insertions beyond `HEAD`). **Prerequisite: commit before Phase 5 work begins.**

### A.2 What PostgreSQL infrastructure already exists

| Layer | State |
|-------|-------|
| Server | **None on this machine** — no `psql`, no `pg_isready`, no `C:\Program Files\PostgreSQL`, no PostgreSQL Windows service, no Docker. PostgreSQL must be provisioned (EDB installer or portable zip; Docker unavailable). |
| Driver | `asyncpg==0.31.0` (async) + `psycopg2-binary==2.9.12` (sync/Alembic) pinned in `backend/requirements.txt` |
| Config | `DATABASE_URL`/`DATABASE_URL_SYNC` required (fail-closed), `DB_SSL` (disable/prefer/require, `require` enforced in production), `ENV` |
| Engine | `backend/app/db/session.py` — async engine, pool 20/10, `ssl` kwarg when DB_SSL require/prefer (skipped for SQLite) |
| Migrations | 13 linear revisions (`001`→`013`), single head, written PG-native: PG `ENUM`s, `JSONB` via `types.py` variants, `server_default`s, UUID. Raw PG-only SQL in `011` (`gen_random_uuid()`) and `012` (`UPDATE…FROM` + window fn). **Never executed against a real PG.** |
| Tests | 160 tests run on SQLite (`sqlite+aiosqlite` + `StaticPool` + `create_all`); **no PG test job exists**; migration DDL is untested. |

### A.3 What can be reused (unchanged)

- **Backend API core**: FastAPI app, all 13 routers (~65 endpoints), 12 services, auth (JWT + MFA + lockout + revocation), audit hash-chain, request-ID middleware, rate limiting, metrics, security headers.
- **SQLAlchemy models**: all 26 tables are PG-portable via `db/types.py` (JSONB/UUID variants). No PG-only ARRAY types.
- **Migrations 001–013**: PG-targeted DDL chain — reusable as the PG schema definition (after fixes in A.4).
- **Tests**: 160-test suite is the regression gate; must stay green.
- **Frontend (React)**: already 100% API-driven (`src/lib/api.ts` with refresh rotation) — no DB coupling.
- **Collectors**: RSS/CVE/CISA feed parsing + VirusTotal lookups are transport/format logic worth keeping; only the persistence target changes.
- **Processing**: scoring/sentiment/threat rules (keyword weights, TextBlob polarity) are pure logic — reusable if ported to service layer or pointed at new storage.
- **Dashboard UI**: all ~70 pages' rendering logic (charts, layout) is reusable; only the data-access lines change.
- **Phase 4 design doc** (4.6 DB hardening: `cix_app`/`cix_migrator`/`cix_readonly` roles, `app`/`audit`/`legacy` schemas) is the target schema blueprint.

### A.4 What must be changed (backend)

1. **Alembic `env.py` imports no models** — `Base.metadata` is empty for autogenerate. Must import all model modules (incl. `auth_security`, `evidence_security`).
2. **`db/models/__init__.py` omits `auth_security` and `evidence_security`** (registered only via service imports — fragile). Add explicit imports.
3. **Model/migration drift**: `audit_logs.resource_type` String(50) in model vs String(100) in migration `009`; model indexes (actor_id, action, resource_type, resource_id, created_at, block_hash) missing from migration `009`.
4. **`alembic.ini` hardcoded default URL** `postgresql://cyberintelx:cyberintelx@localhost:5432/cyberintelx` — remove default credential (fail-closed per 4.13.1 pattern).
5. **Inlined permission checks** remain in route bodies (`cases.py:208` assign role check; `admin_users.py:162` self-protection) — Wave 2 item 4.13.8, folds naturally into Phase 5.
6. **Unfinished RBAC registry** (4.13.8) — recommend completing as part of 5.2 (schema) rather than retrofitting after.
7. **In-memory non-DB state**: IOC enrichment daily counter (`iocs.py:25`), `AlertBus` handler registry — fine for single instance; document for multi-worker.
8. **Non-DB filesystem state**: evidence files (`storage/evidence`), reports (`storage/reports`), uploads — excluded from DB migration; path config must be env-driven and shared with the dashboard's `evidence/` folder story.
9. **`_validate_live_token`** grace period for legacy tokens without `ver` claim — must be closed out at cutover (dashboard auth migration depends on it).

### A.5 What must be migrated

| Artifact | From | To |
|----------|------|-----|
| 10 SQLite databases | `database/*.db` | single PostgreSQL DB, schemas `app`/`audit`/`legacy` (Phase 4 §4.6.4) |
| Complaint data | `complaints.db` (17-col `complaints`, `case_timeline`) | `legacy.complaints` → `app.complaints` (UUID PKs, reference numbers) |
| Intel feed data | `cybercrime.db` (`intelligence_data`) | `app.intel_events` / `legacy.intelligence_data` |
| Officers | `officers.db` (`officers`) | `app.users` (officer rows) + `legacy.officers` |
| Threat feed | `threat_monitoring.db` (`threat_feed`) | `app.intel_events` (source=threat_feed) |
| Users/sessions/audit | `users.db`, `session.db`, `audit.db` | backend `users`/`credentials`/`login_history`/`security_events`/`audit_logs` (replaces dashboard auth entirely) |
| Evidence metadata + custody | `evidence.db`, `chain_of_custody.db` | `app.evidence` + `evidence_access`/`evidence_custody` |
| Timeline | `timeline.db` + `complaints.db.case_timeline` (two parallel mechanisms) | `app.case_status_history` + `case_notes` (single timeline; schema drift `custody` vs `custody_log` resolved) |
| Business logic | `processing/` duplicates (risk scoring, threat scoring, sentiment, enrichment, alert engine, analytics) | port into `backend/app/services/` or read from PG via `cix_readonly` |
| Files | dashboard `evidence/`, `reports/` | backend `EVIDENCE_DIR`/`REPORT_DIR` (env-driven) |

### A.6 Risks

| # | Risk | Severity | Mitigation |
|---|------|----------|------------|
| R1 | **Uncommitted working tree** (entire Phase 3/4 implementation) | HIGH | Commit + tag `phase4` before any Phase 5 change |
| R2 | **No local PostgreSQL** (no server, no Docker, no psql) | HIGH | Provision before 5.1; document install; add `pg_isready` check |
| R3 | **Migration DDL never exercised** (raw PG SQL in 011/012, ENUM/JSONB) | HIGH | First PG `alembic upgrade head` on empty DB is a checkpoint gate; PG CI job |
| R4 | **ID mapping**: dashboard autoincrement INT PKs vs backend UUID PKs (complaints, officers, evidence) | HIGH | Legacy mapping tables with `old_id` ↔ new UUID; migrate children (timeline, custody, cases) via mapping |
| R5 | **Role-model mismatch**: dashboard `Admin/Officer/Victim/Analyst/Viewer` vs backend `admin/officer/investigator/analyst/supervisor/system_auditor` | MEDIUM | Role mapping table + seed; dashboard maps via `/auth/me` |
| R6 | **~150 files hardcode `database/*.db` paths**; only 4 paths centralized | MEDIUM | Centralize in `config/settings.py`; freeze writes at cutover; remove reads after API cutover |
| R7 | **Schema drift**: `custody` vs `custody_log`; `timeline` vs `case_timeline`; ad-hoc `ALTER` scripts | MEDIUM | Canonical target = backend models; legacy tables imported as-is, then reconciled |
| R8 | **Dashboard env**: only Python 3.14 installed (needs 3.11); dashboard deps (nltk, textblob, spacy) unavailable in a test env | MEDIUM | Dashboard smoke needs a 3.11 env; until then verify via static checks + targeted page imports |
| R9 | **Double-write window**: collectors/writers hitting both SQLite and PG during cutover | MEDIUM | Writers migrate first (collectors → API), readers last; feature flags per workflow |
| R10 | **PII at-rest**: complaints contact data plain in SQLite; PG target without 4.13.12 encryption | MEDIUM | PG file/OS encryption at server level; encryption tier-1 tracked as follow-up (4.13.12) |
| R11 | **Timing of dashboard reads**: pandas `SELECT *` full-table scans | LOW | Read-only PG role + indexed views; page-level LIMITs |
| R12 | **Streamlit session auth** (users.db bcrypt) replaced by backend JWT — session semantics change | MEDIUM | Parallel auth: dashboard login calls `/auth/login`, stores token in `st.session_state`, `processing/login_manager` retained as fallback until cutover |

### A.7 Migration dependencies (ordering constraints)

```
5.1 PG foundation
  └─ 5.2 models + Alembic on PG (fixes A.4.1–4, models/__init__ import, run 001–013 on empty PG)   [checkpoint: alembic upgrade head]
       └─ 5.3 SQLite→PG migration tooling (idempotent, mapping tables, dry-run, checksums)
            └─ 5.4 Service layer additions (port scoring/sentiment/threat logic; finish 4.13.8 RBAC)
                 └─ 5.5 API expansion (endpoints the dashboard needs: timeline, custody, officers, complaint update/status, threat feed, intelligence features)
                      └─ 5.6 Dashboard API client (auth, token store, read/write helpers)
                           └─ 5.7 Migrate one workflow (complaint submission end-to-end) → 5.8 Validate
                                └─ 5.9 Migrate remaining workflows (case mgmt → intel → monitoring → admin)
                                     └─ 5.10 Remove direct DB access (freeze SQLite, archive, delete)
```

## B. Current-to-Target Mapping

| Layer | Current | Target | Owner workstream |
|-------|---------|--------|------------------|
| Presentation | Streamlit (~70 pages, pandas over SQLite) + React (API) | Streamlit via API client; React unchanged | 5.6–5.9 |
| API | FastAPI `/api/v1` (~65 endpoints) | same + expansions | 5.5 |
| Service | 12 services (auth, cases, complaints, evidence, intel, iocs, alerts, analytics, reports, audit, scanner) | + complaint risk scoring, sentiment, threat scoring, intelligence features, officer mgmt | 5.4 |
| Persistence | 10 SQLite DBs, raw sqlite3 | single PostgreSQL (schemas `app`/`audit`/`legacy`) | 5.1–5.3 |
| Workers | `collectors/*` write SQLite directly; dashboard triggers via subprocess | collectors → API or direct PG (cix_app); scheduled via API `/intel/collectors/{name}/run` | 5.4, 5.9 |
| Auth | dual: users.db (dashboard) + backend JWT | backend JWT only; dashboard login via `/auth/login` | 5.6 |
| Authz | backend coarse deps + dashboard static `rbac.py` (dead code) | backend `require_permission` matrix (4.13.8, folded into 5.2/5.4) | 5.2, 5.4 |
| Audit | dual: audit.db (dashboard) + backend `audit_logs` chain | backend `audit_logs` only | 5.6, 5.10 |

## C. Database Migration Map

| SQLite DB (source) | Tables | Target (PG) | Method |
|--------------------|--------|-------------|--------|
| `complaints.db` | `complaints`, `case_timeline` | `app.complaints`, `app.case_status_history` (+ legacy tables) | ID-mapped insert, reference_number regenerated, mapping table |
| `cybercrime.db` | `intelligence_data` | `legacy.intelligence_data` → curated to `app.intel_events` | fingerprint-based dedupe |
| `officers.db` | `officers` | `app.users` (role mapping) + `legacy.officers` | email/username match, else new user |
| `threat_monitoring.db` | `threat_feed` | `app.intel_events` (source=`threat_feed`) | fingerprint dedupe |
| `users.db` | `users` | `app.users` + `app.credentials` (bcrypt rehash not needed — same bcrypt) | role mapping (Admin→admin, Officer→officer, Victim→public-complaint profile, Analyst→analyst, Viewer→system_auditor) |
| `session.db` | `sessions` | `app.login_history` (successful sessions mapped; JWT refresh tokens supersede going forward) | mapped insert per decision #5 |
| `audit.db` | `audit_logs` | `app.audit_logs` (imported, chain continued; existing rows re-hashed) | insert with block_index continuing per decision #5 |
| `evidence.db` | `evidence` | `app.evidence` (+ `evidence_access` seed) | ID map via case mapping; sha256 re-verify files |
| `timeline.db` | `timeline` | `app.case_status_history`/`case_notes` | via complaint→case mapping |
| `chain_of_custody.db` | `custody_log` | `app.evidence_custody` | via evidence mapping |

Tooling: new `backend/scripts/migrate_legacy.py` (idempotent, `--dry-run`, `--limit`, per-DB modules, row counts + sha256 checksums report, writes `legacy_migration` table). Runs against `cix_migrator` role. All source DBs are **read-only** during migration; originals kept (archived) until 5.10.

## D. Service Migration Map

| Duplicated logic (processing/) | Dashboard usage | Phase 5 disposition |
|--------------------------------|-----------------|---------------------|
| `complaint_risk_score.py` (keyword weights) | `complaint_form.py` (write path) | Port to `backend/app/services/complaints.py` (score on create) — 5.4 |
| `sentiment_analysis.py` (TextBlob) | collectors/`update_sentiment.py` | Port to service used by collector ingest — 5.4 |
| `threat_score_v2.py` | `threat_score_dashboard.py` | Port to `backend/app/services/intel.py` (score on ingest) — 5.4 |
| `ioc_enrichment.py` (real VT) | `ioc_enrichment_dashboard.py` | Extend `IOCService.enrich` with real providers behind key config — 5.4 |
| `alert_engine.py` | `alert_engine_dashboard.py` | Already superseded by `AlertService`; dashboard page points to API — 5.9 |
| `officer_recommender.py` | not wired (dead-ish) | Superseded by `CaseService.recommend_officer` — remove in 5.10 |
| `evidence_hash.py`/`evidence_manager.py`/`chain_of_custody.py` | `investigation_panel.py`, `officer_portal.py` | Superseded by `EvidenceService` — 5.9 |
| `case_timeline.py`/`timeline_logger.py` | `case_timeline_dashboard.py` | Superseded by case status history/notes — 5.9 |
| analytics/KPI pages (pandas) | ~15 pages | Read via `cix_readonly` PG role (fast path) or `/analytics/*` endpoints (curated) — 5.9 |

## E. API Migration Map

Existing 65 endpoints cover: auth/MFA, complaints (public), cases, evidence + custody, iocs, intel + collectors, alerts, analytics, audit, admin users, reports.

**Gaps the dashboard needs (5.5 additions):**
1. `GET /cases/{id}/timeline` exists — dashboard needs richer `case_notes` + timeline combined view (exists) — verify parity with `timeline.db` semantics.
2. Complaint **status/assignment updates** by officers — backend has no complaint-status endpoint (only public prefs); add `PUT /api/v1/complaints/{id}/status` + `PUT /api/v1/complaints/{id}/assign` (officer-gated).
3. Officer management: `POST /admin/users` covers creation; add officer KPI/`officers` listing for dashboard (partially in `/analytics/officers`).
4. Threat feed/monitoring: `intel_events` covers; add `GET /api/v1/intel/feed` with the same columns as `intelligence_data` (source/title/link/sentiment/threat_score) for dashboard parity.
5. Case notes: exists. Evidence: exists. Alert center: exists.
6. Victim flow: public complaint + track exists (`/public/complaints/{ref}`).
7. Dashboard write paths to migrate: `complaint_form` (→ public API), `investigation_panel` updates (→ new status/assign endpoints), `officer_management` insert (→ `/admin/users`), `my_complaints` (→ public API), timeline/custody writes (→ case/evidence APIs).

## F. Dashboard Migration Map

| Workflow | Pages | API target | Workstream |
|----------|-------|------------|------------|
| Public complaint submission + tracking | `complaint_form`, `track_complaint`, `my_complaints`, `victim_registration`, `victim_dashboard` | `/public/complaints*`, `/auth/*` | 5.7 (pilot), then 5.9 |
| Case management | `case_command_center`, `investigation_panel`, `assigned_cases`, `officer_case_workspace`, `case_assignment_dashboard`, `officer_assignment_dashboard` | `/cases*`, new `/complaints/{id}/status` | 5.9 |
| Evidence & custody | `chain_of_custody_dashboard`, `investigation_panel` (evidence) | `/evidence*` | 5.9 |
| Intelligence/IOC | `ioc_*` (7 pages), `whois/geoip/virustotal/domain/email/hash` (6), `threat_actor`, `entity_resolution`, `fraud_ring`, `campaign`, `link_analysis`, `intelligence_*` (6) | `/iocs*`, `/intel/*` + `cix_readonly` reads for heavy analytics | 5.9 |
| Threat monitoring | `threat_wall`, `threat_ticker`, `live_threat_feed`, `threat_*` (10), `heatmap`, `sector_risk`, `national_threat_center`, `active_incident_center`, `vulnerability_*` (2), `attack_surface`, `advanced_correlation`, `incident_intelligence`, `daily_brief` | `/intel/*`, `/alerts/*`, `cix_readonly` | 5.9 |
| Compliance/security | `alert_center`, `alert_engine_dashboard`, `cyber_fusion_*`, `verification_dashboard`, `investigation_confidence`, `case_intelligence`, `case_prioritization`, `timeline_dashboard`, `fraud_prediction`, `mitre_dashboard` | `/alerts/*`, `/cases/*`, `/analytics/*` | 5.9 |
| Admin | `officer_management`, `executive_dashboard`, `report_center` | `/admin/users`, `/analytics/*`, `/reports/*` | 5.9 |
| Login/logout/session | `login.py`, `logout.py`, `notification_center` | `/auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/me` | 5.6 |

Dashboard API client (`5.6`): `dashboard/api_client.py` — httpx `AsyncClient`-free (Streamlit runs sync) → `requests`-style sync client using `httpx.Client`, base URL from env (`CYBERINTELX_API_URL`, default `http://localhost:8000/api/v1`), token in `st.session_state`, auto-refresh on 401 (mirror `frontend/src/lib/api.ts`), typed helpers per domain. Feature-flag: `MIGRATION_MODE` env — `legacy` (current sqlite) | `api` (new) | `hybrid` (writes via API, reads via PG readonly).

## G. Test Strategy

| Layer | Approach |
|-------|----------|
| Existing 160 backend tests | Must stay green on SQLite (speed) **and** on PG in CI (new job: provision PG service, run suite with `DATABASE_URL=postgresql+asyncpg://…`; adjust for UUID/datetime parity; keep SQLite as default). |
| Migration tooling tests | Fixture-generated SQLite DBs (tiny deterministic datasets) → run migration → assert row counts, field mappings, ID maps, checksums; `--dry-run` produces identical result to run; rerun idempotent. |
| PG schema gate | `alembic upgrade head` on empty PG + `alembic downgrade base` + `upgrade head` cycle; `alembic check` for model drift (requires A.4.1/2 fixes). |
| Data parity | Post-migration report: per-table `(count, sha256(sort(rows)))` source vs target; verify with `dashboard_validation.py` ported to PG. |
| API expansion tests | New endpoints get standard tests: authz matrix (officer/admin/public), audit rows written, rate limits. |
| Dashboard workflow tests | Per-workflow smoke (pilot: complaint submission): render page headless with `MIGRATION_MODE=api` against test API; assert API calls made + no sqlite3 import path executed. Static audit: grep pages for `sqlite3`/`read_sql` — inventory must shrink monotonically (CI check). |
| Rollback drill | Repeat migration on a copy, delete target, restore from archive, verify source intact. |

## H. Rollback Strategy

1. **SQLite is the system of record until cutover is signed off** (5.8/5.9 gates). PG is additive.
2. **Writes first, reads last**: each workflow flips on `MIGRATION_MODE`; any failure flips back per-workflow with zero data loss (PG writes are also recorded in SQLite until per-workflow sign-off or a reconciliation job).
3. **Migration reversibility**: `migrate_legacy.py --rollback` deletes imported rows for a given source DB using the `legacy_migration` ledger; original `.db` files are byte-copied to `backups/` before any run (`processing/backup_manager.py` pattern).
4. **PG down = dashboard read path falls back to `cix_readonly` SQLite reads** only during the transition window (read-only API client falls back to legacy readers via flag).
5. **Commit + tag checkpoints**: `phase5-pg-foundation`, `phase5-data-migrated`, `phase5-api-client`, per-workflow tags; each tag is a restore point.
6. **Deletion (5.10) only after**: 30-day soak, parity report, and an explicit user sign-off. Archived DBs moved to `backups/archive/` (not deleted).

## I. Detailed Implementation Order

**Checkpoint 0 — Baseline (no code changes):**
1. Commit working tree; tag `phase4-complete`. Verify 160 tests green.

**5.1 PostgreSQL foundation:**
2. Provision PostgreSQL (EDB installer; record port/creds in `.env` only). Create roles per 4.6.4 (`cix_app`, `cix_migrator`, `cix_readonly`) + `app`/`audit`/`legacy` schemas (idempotent SQL script `backend/scripts/db_bootstrap.sql`).
3. Write `.env` (from `.env.example`), set `DATABASE_URL`, `DATABASE_URL_SYNC`, `DB_SSL=disable` locally, `ENV=development`. Add `pg_isready`-style connectivity check to CI.
4. **Gate**: backend boots against PG with SQLite-only tests still passing; `GET /health` OK.

**5.2 SQLAlchemy models + Alembic on PG:**
5. Fix `db/models/__init__.py` (import all model modules); import models in `alembic/env.py`; fix `audit_logs` drift + indexes (new migration `014_model_reconciliation`); strip hardcoded URL from `alembic.ini`; fold in 4.13.8 RBAC tables (`roles`, `permissions`, `role_permissions`, `user_roles` + seed) as migration `015_rbac`.
6. **Gate**: `alembic upgrade head` on empty PG; `alembic downgrade base` + re-upgrade; `alembic check` clean; `011`/`012` raw SQL executes.

**5.3 SQLite→PG migration tooling:**
7. `backend/scripts/migrate_legacy.py` with per-DB extractors (C map), ID-mapping tables, fingerprint dedupe, bcrypt passthrough, checksum report, `--dry-run`, ledger table, rollback.
8. Backup all `.db` to `backups/`. Run dry-run, then full migration. **Gate**: parity report approved.

**5.4 Service layer:**
9. Port complaint risk scoring into `ComplaintService.create_complaint`; sentiment + threat scoring into collector ingest path; real VT enrichment behind `VT_API_KEY`; complete 4.13.8 RBAC (`require_permission` + route migration + denial audit) — completes Wave 2 item and removes inlined checks.
10. **Gate**: 160+ new tests green on SQLite + PG CI job.

**5.5 API expansion:**
11. Add endpoints from §E gaps (complaint status/assign, intel feed parity, officer listing). All with permission deps + audit + rate limits.
12. **Gate**: endpoint tests; OpenAPI diff reviewed.

**5.6 Dashboard API client:**
13. `dashboard/api_client.py` + `MIGRATION_MODE` flag; dashboard login via `/auth/login` with role mapping; token refresh.
14. **Gate**: pilot page (complaint form) renders against API in 3.11 env.

**5.7–5.8 Pilot workflow + validation:**
15. Migrate complaint submission+tracking end-to-end (write→API, read→API). Run dashboard_validation parity + page smoke.
16. **Gate**: user sign-off on pilot.

**5.9 Remaining workflows:**
17. Case mgmt → evidence/custody → intelligence/IOC → threat monitoring → admin. Per-workflow: flip flag, smoke, parity, sign-off (one commit + tag each).

**5.10 Remove direct DB access:**
18. Freeze SQLite writes; `processing/*` direct-writers disabled (collectors → API); readers removed per page; delete `database/*.db` references; archive originals; CI enforces no-new-`sqlite3` rule; dead code (`rbac.py`, `officer_recommender.py`, `create_*_db.py` unless needed) removed.
19. **Gate**: full 160-suite + migration + dashboard smokes green; README/AGENTS/docs updated.

---

## Decisions (confirmed 2026-08-20)

1. **Dashboard analytics reads**: hybrid — API for writes and curated KPIs; `cix_readonly` PG role for the ~15 heavy pandas analytics pages (Phase 4 §4.6.4 design).
2. **PostgreSQL provisioning**: EDB Windows installer (no Docker available).
3. **Dashboard auth**: replace `users.db` login with backend JWT at 5.6 (role mapping; `users.db` retired at 5.6).
4. **RBAC 4.13.8**: folded into Phase 5 — `roles`/`permissions`/`role_permissions`/`user_roles` in migration `015_rbac`, `require_permission` enforcement in 5.4.
5. **Legacy data policy**: import everything — `session.db` mapped to `app.login_history` (successful sessions), `audit.db` history imported into `app.audit_logs` with chain continuation.