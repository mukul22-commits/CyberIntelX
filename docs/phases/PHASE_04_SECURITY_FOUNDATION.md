# PHASE 04 — CYBERINTELX SECURITY FOUNDATION ASSESSMENT & DESIGN

**Status:** DESIGN (not implemented)
**Date:** 2026-08-20
**Depends on:** Phase 03 (analytics/reports/metrics + React web)

> This document covers Phase 4.1 (Security Foundation Assessment of the current system)
> and the design-only deliverables 4.2 (Authentication), 4.3 (RBAC), 4.4 (User Management),
> 4.5 (Audit Logging Framework), 4.6 (Database Security Hardening), 4.7 (Evidence Security
> Foundation), 4.8 (Application Security Review), 4.9 (Secure Configuration Management),
> and 4.10 (Dependency Security Audit).
>
> **Scope note:** This is a design document. No code is written and no files are modified
> by this phase. No database migrations are executed and no packages are upgraded.
> Implementation is a later workstream.

---

## PART 4.1 — SECURITY FOUNDATION ASSESSMENT

### 4.1.1 Existing Security Architecture (15 areas)

Assessment of the current system as built through Phases 01–03.

| # | Area | Current implementation | Assessment |
|---|------|------------------------|------------|
| 1 | **Authentication** | `core/security.py` (bcrypt hash + verify, JWT via python-jose HS256), `services/auth.py` (`authenticate`, `create_token_pair`, `refresh`, `logout`). Access token 60 min, refresh token 7 days stored as SHA-256 hash in `refresh_tokens`, rotated on refresh. Min 12-char password at creation. | Solid baseline. Missing: failed-login tracking, account lockout, MFA/TOTP, password expiry, login history, timing-safe comparison is fine via bcrypt. |
| 2 | **User management** | `api/v1/admin_users.py` + `AuthService`: create/list/update/deactivate/reset-password. Self-guards (cannot deactivate self or change own role). `reset_password` revokes all active refresh tokens. Admin seeded from `ADMIN_PASSWORD` env on startup. | Functional CRUD. Missing: approval workflow, user lifecycle states, activity review UI, self-service password change, force-logout, provisioning audit. |
| 3 | **Authorization (RBAC)** | `core/deps.py`: coarse role sets — `OFFICER_ROLES = {officer, investigator, analyst, supervisor}`, `ADMIN_ROLES = {admin, system_auditor}`. Dependencies: `require_public_role`, `require_officer_role`, `require_authenticated`, `require_admin_role`. Evidence scoping is object-level (assigned case only). | No fine-grained permission registry. No `{module}:{action}` matrix. Several checks are inlined in route bodies (e.g., manual case assignment role check in `cases.py`), violating the "permission checks in deps only" rule. |
| 4 | **Database security** | Backend targets PostgreSQL (asyncpg); tests use SQLite. `DATABASE_URL` from settings with a hardcoded default credential `cyberintelx:cyberintelx` in `config.py`. `get_db` commits/rollbacks per request. Parameterized SQL via SQLAlchemy. | No TLS-on-db-link enforcement, no encryption at rest, no column-level encryption for PII, no secrets vault for the DB password (lives in config default / `.env`). |
| 5 | **SQLite implementation** | 10 legacy `.db` files under `database/` (gitignored), plain files, no encryption, filesystem-only access control. Dashboard connects directly with read/write. | Prototype-era storage. No tamper protection, no access controls, no WAL/backup discipline. Legacy modules still read these. |
| 6 | **File handling** | Uploads in `api/v1/evidence.py`: MIME allowlist, 50 MB cap, uuid4 stored filenames, sha256 dedupe, `Path(original_filename).name` sanitization. | Solid path traversal/size control. Missing: antivirus scanning (ClamAV), at-rest encryption, file-type magic-byte verification (relies on client MIME), content filter for executables. |
| 7 | **Evidence handling** | `services/evidence.py`: upload, hash, download (owner/admin only), IOC extraction on analyze. Evidence model has sha256, size, status, analysis JSON. | No chain-of-custody trail, no access-history table, no examiner tracking, no custody transfer, no evidence reporting endpoint. SHA-256 is computed but not re-verified on download. |
| 8 | **Logging** | stdlib `logging.basicConfig` INFO to stdout (no JSON formatter, no request_id, no aggregation). Dedicated `AuditService` records domain actions with a SHA-256 tamper-evidence block chain into `audit_logs`. | Audit trail is strong; operational logging is weak (no structured logs, no correlation IDs, no log shipping/retention). |
| 9 | **Configuration management** | `core/config.py` pydantic-settings from `.env`; `SECRET_KEY` required (validator raises). `.env.example` documents all vars. | No secret manager integration, hardcoded DB creds default, no config signing/validation beyond required SECRET_KEY. |
| 10 | **Dependency security** | `backend/requirements.txt` + root `requirements.txt` pin versions. No lockfile, no `pip-audit`, no SAST, no CI. Legacy audit found 5 unused dependencies. | No automated vuln scanning; risk of known-CVE dependencies (e.g., jose, legacy stack). |
| 11 | **Input validation** | Pydantic v2 on all API write paths; length/size constraints; enum coercion. | Most write models do **not** set `extra="forbid"` (blueprint §10.1 requires it). Legacy dashboard forms still accept free text. |
| 12 | **Error handling** | Per-router `_handle_*_error` helpers map exceptions to HTTP statuses; slowapi 429 handler registered. | No global 500 handler, no sanitized production error body (stack traces possible in dev), no request_id in errors. |
| 13 | **API security** | CORS explicit origins, `SecurityHeadersMiddleware` (nosniff, X-Frame-Options, Referrer-Policy, CSP), slowapi per-route limits (auth 5/min, public 10/min, officer 120/min, admin 60/min), public endpoints reject tokens. | Strong. Missing: TLS enforcement config, machine-to-machine API keys, JWT audience/issuer claims, access-token revocation on deactivation, docs endpoint restriction in prod. |
| 14 | **Session handling** | Refresh tokens hashed in DB, rotated on refresh, revoked on logout/reset. Access tokens are stateless JWTs. | Deactivating a user sets `is_active=False` but does **not** revoke live access tokens (valid up to 60 min) — a real gap. No Redis session store despite `REDIS_URL` configured. |
| 15 | **Backup capability** | SQLite files gitignored; `database/archive/` referenced in docs; no automated backup, no PG dumps, no RPO/RTO, no restore test. | No production backup story. PG-based backend has no backup/restore scripts. |

### 4.1.2 Security Gaps (summary)

1. **No account lockout / failed-login tracking** — brute force on login is only slowed by a 5/min rate limit.
2. **No MFA** — admin and officer accounts are single-factor.
3. **Access tokens survive deactivation** — disabled users keep valid JWTs until expiry.
4. **No fine-grained RBAC** — roles are coarse; permissions are not a modeled, centrally-enforced matrix.
5. **No chain of custody / access history for evidence** — core legal requirement for digital forensics is absent.
6. **No at-rest encryption** for evidence files, DB, or legacy SQLite files.
7. **No antivirus / magic-byte validation** on uploads.
8. **No structured operational logging** (no request_id, no JSON, no shipping).
9. **No dependency vulnerability scanning** (pip-audit) and no CI.
10. **Hardcoded DB credential default** in config; no secret manager.
11. **`extra="forbid"` not enforced** on write schemas.
12. **No production backup/restore capability** for PostgreSQL or evidence storage.
13. **Legacy SQLite DBs** remain unencrypted and uncontrolled.
14. **Swagger `/docs`** is served in production config without an allow-list.
15. **No request_id correlation** across logs, audit, and errors.

### 4.1.3 Vulnerability Assessment

| Vulnerability | Where | Exploit vector | Impact |
|---------------|-------|----------------|--------|
| Brute-force credential stuffing | `/api/v1/auth/login` | Repeated POSTs (5/min/IP rate-limited only) | Account compromise |
| JWT lifetime on disabled account | `AuthService.update_user`, `deps.py` | Replay stolen access token ≤60 min after deactivation | Unauthorized access by terminated staff |
| IDOR on evidence | `services/evidence.py` | Object-level check exists for case-scope; verify re-check on every endpoint incl. analyze | Data exposure if any endpoint misses `_can_access_case` |
| Unsafe file content | `evidence.upload` | Malicious executable/archive uploaded with spoofed MIME | Host compromise / lateral movement |
| PII at rest | DB (complaints, users), evidence storage | Physical access / DB exfil / backup theft | Regulatory breach |
| Log tampering | `audit_logs` | Chain is tamper-evident (hash) but a DB admin can truncate | Loss of forensic accountability |
| Dependency CVE | root + backend requirements | Known vulnerabilities in unpinned transitive deps | RCE/DoS |
| API key in config default | `config.py` DATABASE_URL | Default creds if `.env` not set | Full DB access |
| Legacy SQLite injection surface | legacy dashboard (fixed in tree) | F-string SQL (already fixed) | Residual risk from stale branches |

### 4.1.4 Missing Security Controls

- Brute-force lockout + exponential backoff
- MFA (TOTP) enrollment
- Central permission registry + role→permission matrix enforced in deps
- Evidence chain-of-custody, access history, examiner tracking
- At-rest encryption (disk-level + application-level for PII/evidence)
- Antivirus + magic-byte scanning pipeline
- Structured logging + request_id middleware + log shipping
- JWT hardening (iss/aud claims, short TTL, on-deactivation revocation via token version)
- Secret manager / env-only secrets, no hardcoded defaults
- `pip-audit` + SAST + CI gates
- Automated backup + restore-test playbooks
- Production hardening: docs allow-list, TLS enforcement, trusted-proxy headers for rate limiting

### 4.1.5 Risk Severity

| Severity | Items |
|----------|-------|
| **CRITICAL** | No account lockout/MFA; JWT survives deactivation; no chain of custody for evidence; no at-rest encryption for PII/evidence; hardcoded DB creds default |
| **HIGH** | No backup/restore; no AV/magic-byte on uploads; no dependency scanning; no structured logging/request correlation; `extra="forbid"` not enforced |
| **MEDIUM** | Coarse RBAC w/ inlined checks; docs exposed; legacy SQLite uncontrolled; no secret manager; no JWT iss/aud |
| **LOW** | Log retention policy unspecified; error-body hygiene; rate-limit storage is in-memory by default (single-instance) |

### 4.1.6 Recommended Phase 4 Implementation Roadmap

Ordered by risk:

| Order | Workstream | Area | Exit criterion |
|-------|-----------|------|----------------|
| 1 | **4.2 Authentication hardening** | Auth | failed-login tracking + lockout + TOTP MFA + token version revocation + login history (design in this doc) |
| 2 | **4.3 RBAC implementation** | Authorization | central permission registry + matrix enforced in deps; remove inlined checks |
| 3 | **4.4 User management** | Users | lifecycle states (approved/active/suspended/disabled), activity + login history review |
| 4 | **4.5 Audit logging framework** | Observability | structured audit events taxonomy, request_id correlation, retention + cold storage |
| 5 | **Evidence forensics controls** | Evidence | chain of custody, access history, examiner tracking, download re-verification, AV + magic-byte pipeline |
| 6 | **Data protection** | Storage | at-rest encryption, TLS on DB, secret manager, remove hardcoded defaults |
| 7 | **Operational security** | Ops | pip-audit + SAST + CI, structured logs + shipping, backup/restore playbooks, prod docs allow-list |

---

## PART 4.2 — AUTHENTICATION ARCHITECTURE

### 4.2.1 Requirements coverage

| Requirement | Design |
|-------------|--------|
| User registration by administrator | Admin-only endpoint (already exists) creates user in `APPROVED`/`ACTIVE` state per workflow (4.4) |
| Secure login | Email + password over TLS; bcrypt verify with constant-time comparison; rate-limited + lockout-protected |
| Password hashing | bcrypt (cost factor 12+), **never** plaintext; credentials split from user profile into `credentials` table |
| Password reset | Admin-initiated reset (revokes sessions) + optional self-service reset via one-time token (design below) |
| Account status management | State machine APPROVED → ACTIVE → SUSPENDED → DISABLED; every transition revokes tokens |
| Failed login tracking | `login_history` rows + incrementing failure counter → `security_events` |
| Account lockout | 5 failures → 15 min lockout (exponential backoff: 5, 15, 60 min); unlock by successful auth or admin |
| Session management | Refresh token per device (hashed, rotated, revocable); access token short-lived (15 min) with `token_version` claim |
| Logout handling | Explicit revoke of refresh token + client-side access-token discard |
| Login history | `login_history` table: per-attempt success/failure, IP, user-agent, geo (best-effort), timestamp |

### 4.2.2 Security requirements

- **No plaintext passwords** — bcrypt hash at rest; hash is the only stored credential material.
- **Secure hashing** — bcrypt (cost ≥12); optional pepper in env for defense-in-depth.
- **Secure credential validation** — fetch user + credential by normalized (lowercased) email; verify hash; short-circuit on inactive/locked states; uniform error for "bad user or password" to prevent enumeration.
- **Brute-force prevention** — layered: slowapi rate limit (per-IP) + per-account failure counter + lockout with backoff.
- **Session protection** — refresh token random 48-byte value stored hashed (SHA-256); rotation on every refresh (reuse detection → `security_events.reuse_detected`); access token signed HS256/RS256 with `sub`, `role`, `token_version`, `iat`, `exp`, `iss`, `aud`; `token_version` bumped on password change / deactivation / role change to invalidate all prior access tokens immediately.

### 4.2.3 Database design

#### `users` (existing, extended)

| Field | Type | Notes |
|-------|------|-------|
| id | UUID PK | existing |
| email | string unique | normalized lowercase |
| full_name, designation, phone | string | existing |
| role | enum | 4.3 RBAC roles |
| status | enum | `APPROVED, ACTIVE, SUSPENDED, DISABLED` (replaces boolean `is_active`) |
| token_version | int | bumped to revoke all JWTs on lifecycle changes |
| created_at, updated_at | timestamp | existing |

#### `credentials` (new)

| Field | Type | Notes |
|-------|------|-------|
| id | UUID PK | |
| user_id | FK users | 1:1 |
| password_hash | string | bcrypt |
| failed_login_count | int | resets on success |
| locked_until | timestamp nullable | lockout expiry |
| password_changed_at | timestamp | for password-expiry policy |
| must_change_password | bool | first-login / admin reset |
| created_at, updated_at | timestamp | |

#### `login_history` (new)

| Field | Type | Notes |
|-------|------|-------|
| id | UUID PK | |
| user_id | FK users nullable | null on unknown-email attempts |
| email_attempted | string | for enumeration audit |
| success | bool | |
| ip_address, user_agent | string | |
| reason | string | `ok`, `bad_password`, `locked`, `disabled`, `unknown_user` |
| created_at | timestamp indexed | |

#### `security_events` (new)

| Field | Type | Notes |
|-------|------|-------|
| id | UUID PK | |
| event_type | string | `account_locked`, `unlock_requested`, `refresh_reuse`, `password_changed`, `token_revoked`, `mfa_enrolled`, `mfa_failed` |
| user_id | FK users nullable | |
| detail | JSONB | metadata |
| ip_address, user_agent | string | |
| severity | enum | info/warning/critical |
| created_at | timestamp indexed | |

### 4.2.4 Relationships

```
users 1─1 credentials
users 1─N login_history
users 1─N security_events
users 1─N refresh_tokens (existing)
```

### 4.2.5 Security controls

- Credentials table write-guarded: only `AuthService` touches it; password hash never serialized to API responses.
- Lockout uses per-account counter + `locked_until`; counter incremented in the same transaction as the login attempt.
- Refresh-token reuse (presenting a rotated/revoked token) writes a `refresh_reuse` critical security event and revokes the entire token family.
- MFA (TOTP) — optional enrollment per user; `mfa_secret` (encrypted at rest) + verified counter; enforcement toggle per role; bypass window for newly enrolled users.
- Access tokens validated against `token_version` at dependency layer (decode → compare version → reject if stale).
- All auth outcomes recorded to `login_history` and key mutations to `audit_logs` (4.5).

### 4.2.6 Migration strategy

1. Migration `011_auth_security`: add columns to `users` (`status`, `token_version`), create `credentials`, `login_history`, `security_events`, indexes (`ix_login_history_user_created`, `ix_security_events_type_created`).
2. Data backfill: one-time job moves `users.password_hash` → `credentials.password_hash`, maps `is_active=True → ACTIVE`, `False → DISABLED`, sets `token_version=0`, `must_change_password=false`.
3. Dual-write window: application reads credentials; users.password_hash kept until all consumers cut over.
4. No downtime: additive columns + new tables first; then switch auth logic; drop `is_active` usage after one release cycle.
5. Rollback: downgrade drops new tables and restores boolean mapping from `status`.

### 4.2.7 Implementation plan (ordered)

1. Schema migration + backfill job.
2. `AuthService` refactor: credential split, lockout, login history writes.
3. Token hardening: `token_version`, `iss`/`aud`, 15-min TTL; dep layer validates version.
4. TOTP MFA enrollment + verification endpoints + enforcement toggle.
5. Admin force-logout (bump token_version) + login-history review endpoint.
6. Tests: lockout after 5, backoff, token revocation on deactivation/password change, reuse detection, MFA enrollment flow.

---

## PART 4.3 — ROLE-BASED ACCESS CONTROL

### 4.3.1 Roles

| Role | Code | Purpose |
|------|------|---------|
| System Administrator | `admin` | Full control: users, system config, all data |
| Cyber Crime Supervisor | `supervisor` | Oversight: assign cases, review investigations, approve escalations |
| Investigator | `investigator` | Case + investigation + evidence for own/assigned cases |
| Digital Forensic Examiner | `forensic_examiner` | Evidence acquisition, preservation, examination, custody |
| Threat Intelligence Analyst | `intel_analyst` | IOCs, feeds, campaigns, threat actors, intelligence reports |
| SOC Analyst | `soc_analyst` | Alerts, threat monitoring, triage, escalation |
| Report Analyst | `report_analyst` | Reports, analytics, exports (read + generate) |
| Public Complaint User | `public` | Submit/track complaints; no internal data |
| Read-Only Auditor | `system_auditor` | Audit logs + read-only access; cannot mutate |

> Mapping note: current `officer`/`analyst` roles evolve into `investigator`/`intel_analyst`; existing `system_auditor` retained; `forensic_examiner`, `soc_analyst`, `report_analyst` are new. A data migration maps legacy role values.

### 4.3.2 Permission matrix

Legend: `C` create, `R` read, `U` update, `D` delete, `X` denied.

| Domain:Action | admin | supervisor | investigator | forensic_examiner | intel_analyst | soc_analyst | report_analyst | system_auditor | public |
|---------------|:-----:|:----------:|:-------------:|:-----------------:|:-------------:|:-----------:|:--------------:|:--------------:|:------:|
| complaint:manage | CRUD | RU | RU | R | – | R | R | R | C (own) |
| case:manage | CRUD | CRUD | RU (assigned) | R | R | R | R | R | – |
| case:assign | U | U | – | – | – | – | – | – | – |
| investigation:manage | CRUD | RU | RU (assigned) | RU | R | R | R | R | – |
| evidence:access | CRUD | RU | RU (assigned) | RU | R | R | R | R | – |
| evidence:modify | U | U | U (assigned) | U | – | – | – | – | – |
| evidence:acquire | U | U | – | U | – | – | – | – | – |
| intel:manage | CRUD | RU | R | R | CRUD | R | R | R | – |
| intel:enrich | U | U | – | – | U | U | – | – | – |
| alert:manage | CRUD | RU | – | – | RU | RU | R | R | – |
| alert:escalate | U | U | – | – | – | U | – | – | – |
| report:generate | CRUD | RU | – | – | R | R | CRUD | R | – |
| user:manage | CRUD | – | – | – | – | – | – | – | – |
| config:manage | U | – | – | – | – | – | – | – | – |
| audit:read | R | R | – | – | – | – | – | R | – |
| analytics:read | R | R | R | R | R | R | R | R | – |

### 4.3.3 Access control workflow

1. Request → auth middleware decodes token → `require_permission("module:action")` dependency.
2. Permission check: `user.role → role_permissions → permission set` (cached).
3. Object-level scope check where required: `case:manage` requires membership (assigned officer) or role override.
4. Decision recorded to audit (`audit_logs`, 4.5) on success **and** denial (`RBAC_DENIED` event).
5. Public routes use `require_public_role` (tokenless) — unchanged.

### 4.3.4 Database schema

#### `roles` (new)

| Field | Type | Notes |
|-------|------|-------|
| id | UUID PK | |
| code | string unique | matches enum |
| name, description | string | |
| is_system | bool | non-deletable |

#### `permissions` (new)

| Field | Type | Notes |
|-------|------|-------|
| id | UUID PK | |
| code | string unique | `complaint:manage`, `evidence:acquire`, … |
| module, action | string | decomposed for filtering |
| description | string | |

#### `role_permissions` (new join)

| Field | Type | Notes |
|-------|------|-------|
| role_id | FK roles | composite PK |
| permission_id | FK permissions | |
| granted | bool | negative grants override role defaults |

#### `user_roles` (new join, future multi-role)

| Field | Type | Notes |
|-------|------|-------|
| user_id | FK users | composite PK |
| role_id | FK roles | |
| assigned_by, assigned_at | | audit attribution |

> For Phase 4.3 the `users.role` enum remains the primary role; `user_roles` supports future multi-role without a breaking change.

### 4.3.5 Security rules

- Permissions are enforced **only** in dependencies (`core/deps.py`) — route bodies never inline permission checks.
- Denials are logged and rate-limited-friendly (no information leak beyond 403).
- Seed data: `seed_rbac()` idempotent job inserts roles/permissions/matrix from a single source of truth (the matrix above).
- Matrix changes are migrations (auditable, reversible), not runtime config.

---

## PART 4.4 — USER MANAGEMENT ARCHITECTURE

### 4.4.1 Administrator capabilities

| Capability | Notes |
|------------|-------|
| Create users | email, name, role, designation, phone; credential set by admin or invite flow |
| Assign roles | single role via enum now; multi-role via `user_roles` join later |
| Disable / enable accounts | state transitions; both revoke all sessions (`token_version++` + revoke refresh tokens) |
| Reset passwords | admin-generated or user-set via one-time token; sets `must_change_password`; revokes sessions |
| View user activity | activity feed from `audit_logs` filtered by `actor_id` |
| Review login history | `login_history` per user (success/failures, IP, UA) |

### 4.4.2 User lifecycle

```
        ┌────────────────────────────────────────────────────────┐
        ▼                                                        │
   APPROVED ──(admin approves)──▶ ACTIVE ──(admin suspend)──▶ SUSPENDED
        │                          │  ▲                          │
        │                          │  └──(admin re-enable)───────┘
        │                          ▼
        │                      DISABLED ──(permanent, tokens revoked)
        └────────────────────────────────────────────────────────┘
```

- **APPROVED**: created by admin; cannot log in until approved (no credentials active).
- **ACTIVE**: normal access; `must_change_password` may force a change on first login.
- **SUSPENDED**: temporary; all sessions revoked; login blocked with reason.
- **DISABLED**: terminal (or admin-triggered); all sessions revoked; login blocked.
- Every transition writes a `security_events` row + `audit_logs` entry (actor, reason, before/after).

### 4.4.3 Database structure

- `users` gains `status` enum (replaces `is_active`) and `token_version` (4.2).
- New tables: `credentials`, `login_history`, `security_events` (4.2), `roles`, `permissions`, `role_permissions`, `user_roles` (4.3).
- No new tables specific to user management beyond these; admin operations reuse `audit_logs` (4.5) for activity.

### 4.4.4 Security rules

- Admin self-protection: cannot disable/demote self; last-admin guard (refuse removing the final active admin).
- Role assignment limited to `user:manage` permission.
- Password policy: ≥12 chars, breach-checked via HaveIBeenPwned k-anonymity (optional), no reuse of last N passwords (hash history), expiry policy (config).
- Audit attribution mandatory: every lifecycle transition records actor.

---

## PART 4.5 — AUDIT LOGGING FRAMEWORK

### 4.5.1 Event taxonomy (must record)

**Authentication events:** login success, login failure, logout, password change/reset, MFA enroll/verify/fail, lockout triggered, token reuse detected, token revoked.
**Case events:** create, update, assignment, status change, closure, note added, timeline access.
**Evidence events:** upload, view/access, download/export, verify (hash re-check), chain-of-custody transfer, examiner assigned, analysis run.
**System events:** configuration changes, user lifecycle changes (create/approve/suspend/disable/role change), permission/matrix changes, backup runs, settings changes.
**Intel/alert events:** IOC create/update/delete, collector runs, alert create/acknowledge/resolve/escalate.
**Analytics/report events:** report generate/download.

### 4.5.2 Audit schema

`audit_logs` (extends the Phase 2.8 table; fields per requirement):

| Field | Requirement map | Notes |
|-------|-----------------|-------|
| event_id | id | UUID PK (existing) |
| user_id | actor_id | FK users (existing) |
| action | action | verb string, e.g. `evidence.download` (existing) |
| object_type / object_id | resource_type / resource_id | existing |
| timestamp | created_at | indexed (existing) |
| IP information | ip_address (+ user_agent) | existing |
| result | new | `SUCCESS`, `FAILED`, `DENIED`, `TIMEOUT` |
| severity | new | `info`, `warning`, `critical`, `audit` |
| before / after | existing | JSONB state diffs |
| request_id | existing | correlation |
| block_index / prev_block_hash / block_hash | existing | tamper-evidence chain |
| retention_expires_at | new | supports 4.5.3 retention |

**Additions for Phase 4.5:** `result`, `severity`, `retention_expires_at` columns + `request_id` middleware so every request (and its audit rows) shares one correlation ID.

### 4.5.3 Storage approach

- **Hot**: PostgreSQL `audit_logs` (write-optimized, indexed on `(created_at)`, `(actor_id, action)`, `(resource_type, resource_id)`), append-only at the API layer.
- **Warm**: daily/hourly partition or export to Parquet/JSONL on object storage for queries > 90 days.
- **Cold**: annual encrypted archive (AES-256) with checksums, per legal retention (1 year hot, 7 years cold).
- **Integrity**: existing SHA-256 block chain extended across partitions (chain re-verified on restore); nightly `verify_chain` job + alert on violation.

### 4.5.4 Retention policy

| Tier | Duration | Action |
|------|----------|--------|
| Hot (PG) | 1 year | queryable via `/api/v1/audit` |
| Warm archive | 2–7 years | object storage, monthly export, queryable via analytics tooling |
| Cold | 7+ years | encrypted archive, no online access, restore on legal request |
| Security events (lockout, reuse) | permanent in security context | `security_events` kept 7 years |

### 4.5.5 Security controls

- Append-only: no update/delete API for audit rows; DB role for app user has no DML on `audit_logs` beyond INSERT.
- Tamper evidence: block chain hashing + nightly verification + alerting.
- Access: `audit:read` permission only (admin, supervisor, system_auditor).
- Denial logging: RBAC denials and failed auth are audited with severity `warning`/`critical`.
- No PII over-logging: audit stores object IDs and diffs, not full complaint/evidence content.

---

## APPENDIX — DESIGN CONSTRAINTS & CONVENTIONS

- Single source of truth for the RBAC matrix in code; seeds via idempotent migration.
- All new tables follow existing conventions: UUID PKs, `created_at`/`updated_at`, JSONB for flexible payloads, PG-native types via `backend/app/db/types.py`, Alembic migrations with downgrade.
- Test strategy mirrors existing: SQLite-backed API tests; every security behavior (lockout, revocation, RBAC denial, tamper detect) gets an explicit test.
- Nothing in this document is implemented by Phase 4.1–4.10; these are the designs to be executed by the Phase 4 implementation workstream.

---

## PART 4.6 — DATABASE SECURITY HARDENING (DESIGN)

**Scope note:** Design only. No migrations are written or executed by this part.

### 4.6.1 Current state & threat model

| Layer | Current implementation | Threat |
|-------|------------------------|--------|
| Backend DB | PostgreSQL via asyncpg/SQLAlchemy. `DATABASE_URL` in `core/config.py` has a **hardcoded default credential** (`cyberintelx:cyberintelx`), so a misconfigured deploy silently connects with known creds. | Default-credential DB compromise |
| DB link | No TLS enforcement; `sslmode` not set. | Credential/data sniffing on the network path |
| Legacy SQLite | 10 `.db` files under `database/` (gitignored), plain files, filesystem-ACL only, direct dashboard read/write. | At-rest exposure, tampering, no access control |
| Query layer | All SQL parameterized via SQLAlchemy; no raw string-built SQL in the backend. | Low residual risk (regression only) |
| Schema | No DB-level roles; app connects as a superuser-capable user; `audit_logs` DML not restricted at the DB layer. | Compromised app user can alter/truncate audit rows |

### 4.6.2 Secure connections (design)

- `DATABASE_URL` loses its default in all environments; a validator (same pattern as the existing `SECRET_KEY` check) fails startup when unset.
- New setting `DB_SSL` (`disable|prefer|require`) defaulting to `require` when `ENV=production`; `require` maps to `ssl="require"` in the asyncpg engine (`db/session.py`). Production refuses to start with `disable`.
- Legacy SQLite: no network exposure (local files only) — controls are file-level (4.6.6 tier 3); dashboard access stays local.

### 4.6.3 Query protection (rules)

- Backend: parameterized SQL only — already true; add a repo rule: no `text()` blocks except with bound parameters; no f-string SQL in new code; `project_audit.py`-style checks extended with a banned-pattern lint for `execute(f"` / `f"SELECT`.
- Legacy dashboard: F-string SQL was already fixed in-tree (4.1.3); keep the rule and verify in CI once CI exists.
- Defense in depth: DB-side `CHECK` constraints for enum columns (mirror `IOCType`, `UserRole`, etc.), `NOT NULL` on all business columns, `ON DELETE RESTRICT` FKs so history rows (audit, custody, access) can never be cascade-deleted.

### 4.6.4 Access control (DB roles)

Three PostgreSQL roles, designed now, provisioned by the migration workstream:

| Role | Grants | Used by |
|------|--------|---------|
| `cix_app` | `SELECT/INSERT/UPDATE/DELETE` on app tables; on `audit_logs`: **INSERT only** (no UPDATE/DELETE/TRUNCATE); no DDL; no `pg_write_server_files` | Backend API (all environments) |
| `cix_migrator` | DDL + full rights on app schema | Alembic runs only (CI/deploy step, not runtime) |
| `cix_readonly` | `SELECT` on app tables | Reporting/analytics extraction, backups |

- Schema layout: `app` (all business tables), `audit` (audit_logs + security_events), `legacy` (data imported from SQLite). Cross-schema FKs are allowed but the `cix_app` role must not traverse `audit` beyond INSERT.
- Rationale: a compromised `cix_app` cannot tamper with the tamper-evidence chain (closes 4.1.3 "log tampering" partially at the DB layer).

### 4.6.5 Encryption at rest (design)

| Tier | Scope | Design |
|------|-------|--------|
| 1 — PII columns | `complaints` (contact info, name, email, phone, address), `users.email` optional, `credentials.password_hash` (already hashed — keep), evidence metadata names | Application-level encryption (AES-256-GCM, per-value random IV), data-key wrapped by a master key from the secret manager (`EVIDENCE_ENC_KEY` / `PII_ENC_KEY`, see 4.9). Key-version prefix (`v2:...`) enables rotation without rewrite. |
| 2 — Evidence files | `EVIDENCE_DIR` contents | Chunked AES-256-GCM at write time; per-file data key wrapped by master key; decrypt only in the download/analyze path; keys never touch disk in plaintext |
| 3 — Legacy SQLite | `database/*.db` | Migration target: import into PG `legacy` schema (encrypted per tier 1) and archive the `.db` files in an encrypted volume (BitLocker/OS-level) with restricted ACLs. Until then: OS-level encryption + ACL only, documented as accepted risk. |

- Hashing: SHA-256 columns (evidence, audit chain) remain plain hashes — they are integrity, not confidentiality, controls and must stay queryable for verification.

### 4.6.6 Backup & recovery (design)

| Asset | Backup | RPO | RTO | Restore test |
|-------|--------|-----|-----|--------------|
| PostgreSQL | Nightly `pg_dump` (custom format) + WAL archiving via pgBackRest/Barman | ≤ 5 min | ≤ 1 h | Quarterly restore drill, verified with `amcheck` + audit-chain re-verify |
| Evidence files | Daily sync to cold storage (object storage/S3) with checksum manifest | ≤ 24 h | ≤ 4 h | Monthly spot restore + hash re-verify against DB |
| Legacy SQLite | Nightly copy to `database/archive/` (already referenced) with 30-day retention | ≤ 24 h | ≤ 1 h | Monthly restore test |

- Backups are encrypted at rest and use the `cix_readonly` role for extraction (never `cix_app`).
- No production backup exists today (4.1.5 HIGH) — these playbooks are the Phase 4 implementation deliverable.

### 4.6.7 Integrity checks (design)

- Nightly jobs: (1) audit block-chain re-verify (extends 4.5.3) with alert on violation; (2) evidence files re-hashed and compared to the `sha256` column; (3) PG constraint scan (`amcheck`) + FK orphan report. All results go to `security_events` (4.2 schema) and the metrics endpoint.

### 4.6.8 Schema changes proposed by 4.6 (design summary, not executed)

- New tables (per 4.2/4.3/4.5 designs): `users` (status, token_version), `credentials`, `login_history`, `roles`, `permissions`, `role_permissions`, `user_roles`, `security_events`, extended `audit_logs` (`result`, `severity`, `retention_expires_at`), `evidence_access`, `evidence_custody` (4.7), `cases` (audit metadata).
- New indexes: `(created_at)` on high-volume tables, `(resource_type, resource_id)` on audit, `(role_id, permission_id)` unique on role_permissions, `(user_id, created_at)` on login_history/security_events.
- Missing today (to add in migration): `audit_logs` has no `result`/`severity`/`retention_expires_at`; evidence has no custody/access tables; `security_events` doesn't exist.

### 4.6.9 Implementation order (for the Phase 4 execution workstream)

1. Remove hardcoded `DATABASE_URL` default + `DB_SSL` enforcement → 2. Provision DB roles + schema split → 3. Tier-1/Tier-2 encryption with secret-manager keys → 4. Backup playbooks + restore drills → 5. Integrity jobs → 6. SQLite→PG legacy import + archive.

---

## PART 4.7 — EVIDENCE SECURITY FOUNDATION (DESIGN)

**Scope note:** Design only. No forensic tooling (AV, imaging, carving) is introduced by this part; the goal is the custody/access data model and workflow.

### 4.7.1 Requirements coverage & current state

| Requirement | Current | Gap |
|-------------|---------|-----|
| Evidence registration with unique ID | `evidence` table, UUID PK, uploaded with case association | No human-readable evidence number, no collected-by/collected-at, no category |
| Hash at registration | SHA-256 computed at upload (dedupe + integrity) | Not re-verified on download; no periodic re-hash |
| Case association | `case_id` FK, enforced at upload | OK; add case-state check (evidence only attachable to active cases) |
| Access tracking | None | **No `evidence_access` table** — every view/download/analyze is invisible |
| Chain of custody | None | **No custody records** — transfer/release are not tracked |
| Examiner tracking | `analyze` records `analysis_result` JSON only | No examination records (who, when, what, outcome) |
| Integrity verification | sha256 column | Re-verify on download + nightly job (4.6.7) |

### 4.7.2 Data model (design)

`evidence` additions:

| Field | Type | Notes |
|-------|------|-------|
| evidence_number | text, unique | `EV-YYYY-NNNNNN`, generated on registration |
| custody_status | enum | `IN_CUSTODY` / `CHECKED_OUT` / `RELEASED` / `SEALED` |
| collected_at / collector_id | timestamptz / FK users | examiner attribution |
| category | enum | e.g. `DEVICE_IMAGE`, `DOCUMENT`, `LOG`, `MEDIA`, `OTHER` |
| source_device | text | optional origin info |
| sealed_at | timestamptz | set when custody is sealed |

New `evidence_access` (one row per access):

| Field | Notes |
|-------|-------|
| id (UUID PK), evidence_id (FK), user_id (FK) | composite index `(evidence_id, accessed_at)` |
| action | `view` / `download` / `analyze` / `export` / `denied` |
| accessed_at, ip_address, request_id, reason | request_id ties to 4.5 correlation |
| result | `SUCCESS` / `DENIED` |

New `evidence_custody` (chain of custody):

| Field | Notes |
|-------|-------|
| id, evidence_id | FK RESTRICT |
| from_user_id (nullable = external/source), to_user_id | transfer edges |
| transferred_at, received_at, reason | received_at confirms handover |
| custody_number | ordinal per evidence, links to next/prev |

New `evidence_examinations` (analysis runs):

| Field | Notes |
|-------|-------|
| id, evidence_id, examiner_id | FK users |
| started_at / completed_at, tool, findings_summary | JSONB findings; `analysis_result` on evidence becomes the latest examination snapshot |

### 4.7.3 Workflow (design)

1. **Registration**: upload → magic-byte sniff (4.8) → AV scan → store encrypted (4.6.5 tier 2) → SHA-256 computed and stored → `evidence_number` issued → `evidence_access` row (action=view, actor=uploader) + audit event `evidence.upload`.
2. **Download**: decrypt → **re-hash stored bytes and compare to DB sha256** → mismatch: block, audit `critical` + `security_events` alert; match: `evidence_access` row (action=download) + audit.
3. **Analysis**: requires `forensic_examiner` permission (4.3 matrix); opens `evidence_examinations`; latest findings mirrored to `analysis_result`; access + audit rows written.
4. **Custody transfer**: initiated by admin/forensic_examiner (`evidence.custody_transfer`), recipient confirms (`received_at`), chain appended; SEALED evidence cannot be transferred.
5. **Release**: sets `RELEASED`, reasons recorded, chain closed.

### 4.7.4 Security controls

- Object-scope gate: existing `_can_access_case` (owner/admin) retained as the baseline; every evidence endpoint — including `analyze` — must re-check it (4.1.3 IDOR finding).
- Every evidence action (incl. DENIED) is written to `evidence_access` **and** audited via `AuditService` (result/severity per 4.5.2).
- Integrity: download-time re-verify + nightly re-hash job (4.6.7); alerting on any mismatch.
- Retention: custody/access records retained 7 years (matches audit cold tier, 4.5.4); evidence files per legal schedule.

### 4.7.5 Integration points

- `services/evidence.py` + `api/v1/evidence.py` (upload/download/analyze) — the only code touched at implementation time.
- RBAC matrix (4.3): `evidence:read`, `evidence:analyze`, `evidence:export`, `evidence:transfer` permissions.
- Audit service (4.5), `security_events` (4.2), reports module (Phase 03) gains an evidence-inventory + custody report.

---

## PART 4.8 — APPLICATION SECURITY REVIEW (DESIGN)

Format per finding: **Location / Problem / Risk / Recommended fix / Testing method.** Findings are grounded in the code as of Phase 03.

### 4.8.1 Input validation

- **Location:** `backend/app/schemas/*.py` (all write models).
- **Problem:** Most schemas do not set `extra="forbid"` (blueprint §10.1 requirement); unknown fields are silently accepted.
- **Risk:** MEDIUM — tolerance of attacker-supplied fields can mask schema drift and bypass validation in future fields.
- **Fix:** Shared base model with `model_config = ConfigDict(extra="forbid")`; adopt across all write schemas.
- **Test:** POST with an unknown field → expect 422; unit test on the base class.

### 4.8.2 Upload MIME trust & content validation

- **Location:** `api/v1/evidence.py` `upload` (accepts client-declared `Content-Type`; 50 MB cap + extension + uuid4 filename are present).
- **Problem:** Magic-byte verification is absent — a spoofed `image/png` header can smuggle an executable; no AV scan (4.1.5 HIGH).
- **Risk:** HIGH — host compromise if a malicious file is later opened by tooling.
- **Fix:** Sniff magic bytes (e.g. `python-magic`/file-type) against the allowlist; reject mismatches with 415; enqueue to ClamAV scan pipeline before `status=registered`; keep size cap + uuid4 storage.
- **Test:** upload EXE with `image/png` MIME → rejected; EICAR string → blocked by AV step; oversized file → 413.

### 4.8.3 SQL injection

- **Location:** All backend DB access (`services/*`, SQLAlchemy); legacy dashboard (fixed in-tree, 4.1.3).
- **Problem:** None found — all queries parameterized; risk is regression-only.
- **Risk:** LOW (mitigated).
- **Fix:** Repo rule: no f-string/concatenated SQL, no `text()` without bound params; add banned-pattern lint.
- **Test:** DAST-style payloads (`' OR 1=1--`, UNION attempts) against search/filter endpoints → no data leakage, no 500s.

### 4.8.4 Path traversal / filename handling

- **Location:** `api/v1/evidence.py` (stored as `uuid4` names; `Path(original_filename).name`).
- **Problem:** Traversal already neutralized by uuid4 rename + basename extraction.
- **Risk:** LOW (mitigated).
- **Fix:** Keep; add a positive assertion that `stored_path` stays inside `EVIDENCE_DIR` (defense in depth).
- **Test:** `../../etc/passwd` and encoded variants in filename → stored under uuid4, no traversal.

### 4.8.5 Command injection

- **Location:** Backend has no subprocess execution of user input; legacy collectors invoke OS tools by fixed command lines.
- **Problem:** None found.
- **Risk:** LOW.
- **Fix:** Rule: never interpolate user data into shell strings; prefer `shlex` lists; grep-check in review.
- **Test:** grep-based audit + payload review on any new subprocess code.

### 4.8.6 Cross-site scripting (XSS)

- **Location:** React pages render complaint/case/evidence text (React escapes by default); legacy Streamlit dashboards render analysis/IOC content; future report HTML exports.
- **Problem:** React is safe by default; risk is in dashboard markdown/HTML rendering and any report HTML export.
- **Risk:** MEDIUM (dashboard), LOW (React).
- **Fix:** No `dangerouslySetInnerHTML` without sanitization; dashboard rendering of analysis results must escape HTML; HTML report exports use an allowlist sanitizer (reportlab PDF is safe by construction).
- **Test:** Stored-XSS payload in complaint text → rendered inert in React; dashboard output escapes `<script>`.

### 4.8.7 CSRF

- **Location:** JWT in `Authorization` header (no cookies) across the API.
- **Problem:** Header-based auth is not CSRF-applicable; no cookie issuance exists.
- **Risk:** LOW (not applicable).
- **Fix:** Keep the no-cookie stance; document that any future cookie-based session needs CSRF tokens.
- **Test:** Cross-origin POST with credentials → blocked by CORS (already restricted) + no side effects.

### 4.8.8 Error handling & information disclosure

- **Location:** `backend/app/main.py` (per-router `_handle_*_error` helpers; slowapi 429 handler; no global 500 handler, no request_id in error bodies).
- **Problem:** Unhandled exceptions surface default tracebacks in dev; production error bodies are not sanitized or correlated.
- **Risk:** MEDIUM — stack traces leak internals; uncorrelated errors impede incident response.
- **Fix:** Global exception handler returning `{"error": "internal_error", "request_id": ...}` with details logged server-side only; `request_id` middleware (4.5.2) generating and echoing the ID.
- **Test:** Trigger 500 via bad input → response has no traceback, contains request_id; logs carry the same ID.

### 4.8.9 Sensitive data exposure

- **Location:** `/docs` (Swagger) served unconditionally; `config.py` hardcoded `DATABASE_URL` default; audit rows store diffs, not PII (good).
- **Problem:** Docs exposure in prod aids reconnaissance; default DB creds are a CRITICAL finding (4.1.5).
- **Risk:** HIGH.
- **Fix:** Docs allowed only when `ENV != production` or behind an IP allow-list (4.9.2); remove default creds; redact secret values in logs (4.9.3).
- **Test:** prod-mode request to `/docs` → 404/403; config dump never contains secret values.

### 4.8.10 JWT hardening

- **Location:** `core/security.py` / `services/auth.py` (HS256, no iss/aud, no revocation on deactivation).
- **Problem:** Disabled users keep valid access tokens ≤ 60 min; tokens lack audience/issuer scope.
- **Risk:** HIGH (4.1.5).
- **Fix:** Per 4.2 design — `token_version` claim checked against `users.token_version` in deps (revokes on deactivate/reset), add `iss`/`aud` claims and validate them.
- **Test:** deactivate user → existing access token rejected on next call (within TTL); token with wrong aud → 401.

### 4.8.11 Dependency risk

- **Location:** `backend/requirements.txt`, root `requirements.txt`, `frontend/package-lock.json`.
- **Problem:** See 4.10 — backend transitive `ecdsa` CVE, stale pins; legacy stack 41 CVEs in unused packages.
- **Risk:** HIGH (legacy stack), MEDIUM (backend pins).
- **Fix:** Per 4.10 plan: drop unused legacy deps; refresh backend pins to venv parity; pin `python-jose[cryptography]` to remove `ecdsa`; CI gates once CI exists.
- **Test:** `pip-audit` returns 0 for the backend; `npm audit` stays 0.

### 4.8.12 Rate-limit storage & multi-instance

- **Location:** `core/rate_limit.py` (in-memory storage unless `RATE_LIMIT_STORAGE` set).
- **Problem:** Per-process counters — a 5/min auth limit becomes N×5/min across N instances.
- **Risk:** MEDIUM (deployment-dependent).
- **Fix:** Set `RATE_LIMIT_STORAGE` to Redis (`REDIS_URL` already configured) in production.
- **Test:** Two workers share one limiter → aggregate 429 enforced.

### 4.8.13 Security headers / HSTS

- **Location:** `core/security.py` `SecurityHeadersMiddleware` (nosniff, X-Frame-Options DENY, Referrer-Policy, CSP).
- **Problem:** Good baseline; no HSTS because TLS is not yet enforced.
- **Risk:** LOW.
- **Fix:** Add `Strict-Transport-Security` once TLS termination is configured (4.6.2).
- **Test:** header present over HTTPS; absent over plain HTTP (correct behavior).

### 4.8.14 Summary

| Severity | Findings |
|----------|----------|
| CRITICAL | Default DB creds in config (4.8.9) |
| HIGH | Upload content trust (4.8.2); JWT revocation gap (4.8.10); legacy dependency CVEs (4.8.11) |
| MEDIUM | extra="forbid" (4.8.1); dashboard XSS surface (4.8.6); error disclosure (4.8.8); rate-limit storage (4.8.12) |
| LOW | SQLi regression risk (4.8.3), path traversal (mitigated, 4.8.4), command injection (4.8.5), CSRF (n/a, 4.8.7), HSTS (4.8.13) |

---

## PART 4.9 — SECURE CONFIGURATION MANAGEMENT (DESIGN)

### 4.9.1 Current state

- `core/config.py` (pydantic-settings) reads `.env`; `SECRET_KEY` required via validator (fail-fast pattern exists); `.env.example` documents all variables.
- **Problems:** hardcoded `DATABASE_URL` default with known credentials; `ADMIN_PASSWORD` must exist at startup (env is fine, but no secret manager); `RATE_LIMIT_STORAGE` defaults to in-memory; no key rotation; no dev/prod fail-closed gate; config values are never redacted in logs.

### 4.9.2 Design

**No hardcoded secrets — fail closed.**
- All secrets become required environment variables in production: `DATABASE_URL`, `SECRET_KEY`, `ADMIN_PASSWORD`, `PII_ENC_KEY`, `EVIDENCE_ENC_KEY`, `TOTP_ISSUER`, `REDIS_URL`. A startup validator (same pattern as `SECRET_KEY`) aborts with a named list of missing variables.
- `ENV` gates behavior: `production` ⇒ no `/docs`, `DB_SSL=require`, rate-limit storage must be Redis, debug off. `development` may use dev-only defaults — never in production.

**Secret manager integration (interface design, no vendor lock).**
- `SecretProvider` abstraction (`core/secrets.py`): `get_secret(name)`, `get_secret_version(name, version)`, `rotate(name, new_value)`; implementations: `EnvSecretProvider` (dev/test), `VaultSecretProvider` / `AwsSecretsProvider` (prod, chosen at Phase 4 execution).
- Backwards-compatible dual-read: keys carry a version prefix (`v2:...`), enabling rotation without downtime (read both versions, write new).
- `.env` is gitignored (verify); `.env.example` stays secret-free by definition; CI injects secrets via its own secret store, never via repo files.

**Access rules.**
- Secrets exist only in env or the vault — never in source, docs, or git history.
- DB `cix_app` role (4.6.4) never holds the encryption keys; application decrypts in-process only.
- Config dump/logging is redacted: log secret *names* and set/unset state, never values.

**Rotation strategy.**

| Secret | Rotation period | Mechanism |
|--------|-----------------|-----------|
| `SECRET_KEY` (JWT signing) | 30 days | dual-key acceptance window: verify with old + new, sign with new |
| `DATABASE_URL` password | 90 days | vault rotation + app restart; `cix_app` password rotated by `cix_migrator` |
| `PII_ENC_KEY` / `EVIDENCE_ENC_KEY` | 90 days | wrap new data keys; old master key retained for decrypt of historical values (version prefix) |
| `ADMIN_PASSWORD` | on admin change | rotate via admin_users reset flow, not env surgery |
| TOTP secrets | per user | re-enrollment flow (4.2) |

### 4.9.3 Validation & self-check

- Startup self-check: after config load, ping DB, verify encryption keys are present and test a decrypt round-trip, confirm `ENV`-appropriate docs/TLS mode — all failures are fatal with a named cause.
- Config changes are audited (4.5): `config.change` events on startup with version/source; deployment diffs stored with releases.

---

## PART 4.10 — DEPENDENCY SECURITY AUDIT

**Method:** `pip-audit` (OSV data, venv = installed backend stack + root `requirements.txt` resolution) and `npm audit` (frontend lockfile). Run 2026-08-20 on this repo. **No packages were upgraded by this part** (per scope); this is the report and plan.

### 4.10.1 Backend (venv, running stack) — 1 vulnerability

| Package | Version | Advisory | Issue | Fix |
|---------|---------|----------|-------|-----|
| `ecdsa` (transitive via `python-jose`) | 0.19.2 | PYSEC-2026-1325 / CVE-2024-23342 | Minerva timing side-channel on ECDSA P-256 signing | No upstream fix published |

- **Risk: LOW.** `python-jose` is used for **HS256 only** (`core/security.py`); the EC/ECDSA code path is never exercised. Residual risk exists only if ES/EC algorithms are ever enabled.
- **Plan:** Pin `python-jose[cryptography]` (replaces the pure-python `ecdsa` backend entirely) or, if kept, document the accepted-risk rationale in the dependency manifest.

### 4.10.2 Backend — stale pins (no CVEs, but a hygiene finding)

| Package | `backend/requirements.txt` pin | Installed in venv |
|---------|-------------------------------|-------------------|
| fastapi | 0.115.0 | 0.141.1 |
| SQLAlchemy | 2.0.35 | 2.0.52 |
| pydantic | 2.9.0 | 2.13.4 |
| uvicorn | 0.30.0 | 0.49.0 |

- The requirements file is older than the tested/installed stack. **Plan:** refresh pins to the venv-verified versions and lock them; add `pip-compile` lockfile; gate on the 126-test suite (which is green on the venv versions).

### 4.10.3 Frontend — clean

- `npm audit` → **0 vulnerabilities** in the React/Vite lockfile.

### 4.10.4 Legacy stack (root `requirements.txt`) — 41 vulnerabilities in 4 packages

| Package | Version | Vulns | Representative advisories | Fix |
|---------|---------|-------|---------------------------|-----|
| `gitpython` | 3.1.50 | 15 | incl. CVE-2026-73620 (RCE), multiple GHSA RCE/DoS | 3.1.58 |
| `pillow` | 12.2.0 | 20 | Native heap OOB writes (`paste`/`crop`/`alpha_composite` coordinate overflow, ImageCms mode mismatch); DoS via EPS `%%BeginBinary` loop, BDF/PDF/JP2 decompression bombs; info disclosure via McIdas mmap stride + TGA RLE OOB read | 12.3.0 |
| `nltk` | 3.9.4 | 4 | resource/path handling advisories | 3.10.0 |
| `setuptools` | 82.0.1 | 2 | PYSEC-2026-3447 (MANIFEST.in Unicode normalization bypass → secret disclosure in sdists) | 83.0.0 |

**Key finding — these are dead dependencies.** A full-repo import scan found **zero** references to `gitpython`, `nltk`, or `PIL/pillow` in any `.py` file (collectors, processing, dashboard, scripts, database). They are declared in `requirements.txt` but never imported.

- **Risk:** HIGH **only if** the packages ever run; today they are not imported, so the practical risk is LOW — but they are a liability (any future code that imports them inherits the CVEs) and they were flagged as unused by the earlier legacy audit (5 unused dependencies).
- **Plan (no automatic upgrade):**
  1. **Remove** `GitPython`, `nltk`, `pillow` from root `requirements.txt` (verified unused) — eliminates 39 of 41 findings outright.
  2. Upgrade `setuptools` ≥ 83.0.0 (build-time hygiene, no runtime impact).
  3. If any future feature needs image/NLP/git handling, add the package back at a patched version at that time.
  4. Legacy dashboard smoke test after any requirements change (collector scripts + `python setup_project.py`).
- Spacy ecosystem pins (`spacy 3.8.13`, `thinc`, `preshed`) do not conflict with the setuptools bump; no transitive conflicts observed for the removals (independent packages).

### 4.10.5 Risk classification & action summary

| Severity | Package | Action |
|----------|---------|--------|
| CRITICAL | gitpython (CVE-2026-73620 RCE) | Remove (unused) |
| HIGH | pillow native OOB (RCE-adjacent heap corruption) | Remove (unused) |
| MEDIUM | nltk, setuptools | Remove / bump ≥ 83.0.0 |
| LOW | ecdsa (HS256-only usage) | `python-jose[cryptography]` pin |
| LOW (hygiene) | stale backend pins | Refresh to venv parity + lockfile |
| CLEAN | frontend | None |

### 4.10.6 Automation (Phase 4 roadmap, order 7)

- Add CI gates once CI exists: `pip-audit` on backend (fail on new vulns with `--min-severity` policy), `npm audit --audit-level=high`, and the banned-SQL/`extra="forbid"` lint checks from 4.8. Document any accepted-risk dependency with a rationale comment in `requirements.txt` so future scans don't re-flag it.

---

## PART 4.11 — BACKUP & RECOVERY DESIGN (DISASTER RECOVERY FOUNDATION)

**Scope note:** Design only. No backup jobs, scripts, or tooling are installed by this part. This extends 4.6.6/4.6.7 into a complete DR foundation.

### 4.11.1 Current state & objectives

| Asset | Today | Gap |
|-------|-------|-----|
| PostgreSQL (backend data) | None | No dumps, no WAL archiving, no restore capability |
| Evidence files (`EVIDENCE_DIR`) | None | No off-site copy, no checksum manifest |
| Configuration / secrets | `.env` (gitignored), secret manager design (4.9) | No encrypted config snapshot, no documented restore |
| Legacy SQLite | Files gitignored; `database/archive/` referenced in docs only | No scheduled copy, no retention, no restore test |
| Audit trail | In PG (hot) | Covered by PG backups; cold tier per 4.5.4 |

**Recovery objectives (targets for the implementation workstream):**

| Metric | Definition | Target |
|--------|-----------|--------|
| **RPO (Recovery Point Objective)** | Maximum acceptable data loss on disaster | PG ≤ 5 min (WAL archiving); evidence ≤ 24 h; config ≤ 24 h; legacy SQLite ≤ 24 h |
| **RTO (Recovery Time Objective)** | Maximum acceptable downtime to restore service | PG ≤ 1 h; evidence ≤ 4 h; config ≤ 15 min; legacy SQLite ≤ 1 h |
| Combined | Full-service DR target | RPO 5 min / RTO 2 h (PG + evidence + config restore chain) |

### 4.11.2 Backup matrix (design)

| Asset | Method | Cadence | Retention | Off-site | Encryption | Integrity check |
|-------|--------|---------|-----------|----------|------------|-----------------|
| PostgreSQL | `pg_dump` custom-format full + WAL archiving (pgBackRest/Barman) | Nightly full 00:30, WAL continuous | 30 dailies, 12 weeklies, 12 monthlies | Object storage / second region | AES-256 at rest | `pg_restore --list` after each dump + quarterly restore drill |
| Evidence files | Incremental sync (rclone/restic) with checksum manifest | Nightly 01:00 + on-new-file trigger | 30 dailies, 12 monthlies | Cold object storage | AES-256-GCM (per-file data keys, 4.6.5 tier 2) | Manifest re-verify: every file re-hashed vs DB `sha256` |
| Configuration | Encrypted snapshot of `.env` + vault export; non-secret config in git | On-change (git hook / post-deploy) | 12 versions | Vault/secret store (source of truth, 4.9) | Vault-native | Restore drill: config applied to staging boots successfully |
| Legacy SQLite | Nightly `robocopy`/`xcopy` copy to `database/archive/` | Nightly 02:00 | 30 days | Local + object storage | OS-level volume encryption | Hash manifest + spot restore test |
| Audit cold tier | Monthly export per 4.5.3 | Monthly | 7 years | Encrypted archive | AES-256 | Chain re-verify on restore (4.5.3) |

### 4.11.3 Per-asset strategy (design)

**Database (PostgreSQL).**
- Nightly full dump via `pg_dump -Fc` run as `cix_readonly` (4.6.4) — never `cix_app`.
- Continuous WAL archiving (pgBackRest stanza or Barman) for RPO ≤ 5 min.
- Backups land in a staging dir on the DB host, then are shipped (encrypted, `--compress`) to cold object storage; the local copy is cleaned after successful ship + verification.
- **Do not** rely on SQLite-era conventions; the legacy `.db` files are handled separately (below).

**Evidence files.**
- Immutable object model (uuid4 names) makes incremental sync safe: only new/removed files change between runs.
- Checksum manifest (`sha256` per file) generated at backup time and compared against the DB `evidence.sha256` column; any mismatch is a CRITICAL `security_events` alert (tamper or corruption signal).
- Deleted evidence files are never purged from backups (retention schedule only).

**Configuration.**
- Source of truth = secret manager (4.9.2); `.env` is a dev convenience only.
- Post-deploy: config snapshot (redacted dump + secret names) stored with the release; restore = re-apply vault version + env vars, never a file copy of `.env`.

**Legacy SQLite.**
- Nightly copy preserves the ability to serve the dashboard during PG-migration; after the 4.6.8 legacy import, archive the `.db` files permanently (encrypted volume).

### 4.11.4 Scheduling (design)

- Cron/job definitions (single schedule table, `backup_jobs` + `backup_runs` in `security_events`-adjacent schema for observability):

| Job | Schedule | Window | Alert on |
|-----|----------|--------|----------|
| PG full dump | Daily 00:30 | ≤ 15 min | failure, size anomaly (±50% vs 7-day avg) |
| WAL archiving | Continuous (every `archive_timeout`) | — | gap > 5 min |
| Evidence sync | Daily 01:00 | ≤ 30 min | failure, checksum mismatch |
| SQLite archive | Daily 02:00 | ≤ 10 min | failure |
| Config snapshot | On-change | — | failure |
| Audit cold export | Monthly 1st, 03:00 | ≤ 2 h | failure |
| Integrity sweep (4.6.7) | Nightly 03:30 | ≤ 30 min | any violation |

- All job results exposed via Prometheus (Phase 03 metrics) + `security_events`; no silent failures (4.11.8).

### 4.11.5 Backup validation (design)

- **Restore verification**: every PG dump is `pg_restore --list`-parsed; nightly `cix_readonly` SELECT on a throwaway restore (staging) weekly.
- **Checksum layer**: evidence manifest vs DB hashes nightly; backup archives checksummed (SHA-256 of archive files) at ship time and re-verified before cold-store deletion of the local copy.
- **Database integrity**: `amcheck` + FK orphan scan (4.6.7) on the restored copy, not just the live DB.
- **Audit chain**: re-verify SHA-256 block chain on the restored copy (4.5.3) — a restore that breaks the chain must not be promoted to production.
- **RPO/RTO measurement**: each drill records measured recovery time vs targets (4.11.7); sustained miss = schedule/architecture review.

### 4.11.6 Restore process (runbook design)

1. **Declare incident** → severity + `security_events` entry, notify on-call (pager).
2. **Classify asset loss** (DB / evidence / config / mixed) per 4.11.9 table.
3. **DB restore**: provision target PG → restore latest full dump → replay WAL to chosen point (RPO) → run `amcheck` + audit-chain verify → point `DATABASE_URL` at restored instance → smoke test (`/healthz`, login, one read per domain) → promote.
4. **Evidence restore**: mount/sync cold-store manifest → verify each restored file hash vs DB → re-enable uploads → spot-verify download path (re-hash on download, 4.7.4).
5. **Config restore**: apply vault version + env vars → run startup self-check (4.9.3) → confirm docs/TLS mode per `ENV` → smoke test auth.
6. **Legacy restore**: copy archived `.db` set → dashboard smoke test → quarantine originals for review.
7. **Post-restore**: re-run integrity sweep, confirm backups resume, audit `backup.restore` event (4.5), write post-incident review.

### 4.11.7 Recovery testing (design)

| Drill | Cadence | Scope | Success criteria |
|-------|---------|-------|------------------|
| DB restore (staging) | Weekly | Full dump + WAL replay on staging | Restore ≤ 1 h, amcheck clean, audit chain valid |
| Evidence spot restore | Monthly | Random 10 files from cold store | All hashes match DB, download path works |
| Config apply | Monthly | Vault version → staging boot | Boots, self-check passes |
| Full DR exercise | Quarterly | DB + evidence + config on a fresh environment | Combined RTO ≤ 2 h, RPO ≤ 5 min, all smoke tests green |
| Ransomware/corruption simulation | Quarterly | Restore-from-backup after deliberate corruption | Chain detects tamper, restore succeeds, post-restore sweep clean |

### 4.11.8 Failure handling (design)

- **Failed backup** → retry once (15 min), then alert + `security_events` (severity `warning`); two consecutive failures escalate to `critical`.
- **Checksum mismatch** (evidence manifest vs DB) → block download/analyze of the affected evidence (4.7.4), alert `critical`, quarantine the file.
- **Restore failure** → fall back to previous full + older WAL (older RPO accepted under declared degradation); document accepted loss in the incident log.
- **Partial loss** (subset of files) → restore only the manifest-listed subset; never promote a partial restore to production without amcheck + audit-chain verification.
- **Backup storage loss** → off-site copy is the recovery path; local staging is never the only copy (4.11.2 "Off-site" column).
- All failures append to `backup_runs` with timestamps, sizes, and errors for post-incident review.

### 4.11.9 DR scenarios (summary)

| Scenario | Restore path | Measured target |
|----------|--------------|-----------------|
| Single DB corruption | Full dump + WAL replay | RTO ≤ 1 h, RPO ≤ 5 min |
| DB host loss | New host + same procedure | RTO ≤ 2 h (provisioning included) |
| Evidence store loss | Cold-store sync + hash verify | RTO ≤ 4 h |
| Config/secrets loss | Vault re-apply + self-check | RTO ≤ 15 min |
| Ransomware on host(s) | Immutable cold-store restores, quarantine originals | Per asset above |
| Full region/site loss | Second-region copies (PG, evidence, config) | RTO ≤ 4 h, RPO ≤ 5 min (PG) |
| Legacy SQLite corruption | `database/archive/` copy | RTO ≤ 1 h |

---

## PART 4.12 — SECURITY TESTING FRAMEWORK

**Scope note:** Test design only. Test execution is part of the Phase 4 implementation workstream (each roadmap item in the Final Review lists its testing requirements; this part defines the framework and the acceptance gate).

### 4.12.1 Test scope map

| Area | Source of truth (design) |
|------|--------------------------|
| Authentication | 4.2 (lockout, TOTP, token_version, login history) |
| Authorization | 4.3 (permission matrix) + current `core/deps.py` |
| RBAC | 4.3 (roles/permissions schema) |
| Database security | 4.6 (roles, TLS, encryption, constraints) |
| File handling | 4.8.2 (magic bytes, AV, size caps) |
| Evidence security | 4.7 (custody, access, re-verification) |
| Input validation | 4.8.1 (`extra="forbid"`) + Pydantic conventions |
| Session management | 4.2 (refresh rotation, revocation) |
| Configuration security | 4.9 (fail-closed, docs gating, redaction) |

### 4.12.2 Test cases (design)

Naming convention `ST-<area>-<nn>`. "Expected result" is the pass condition; every case maps to at least one existing or new pytest test (framework: current `pytest` + `httpx`/TestClient pattern from `backend/tests/`).

**Authentication (`ST-AUTH`)**

| ID | Test case | Expected result |
|----|-----------|-----------------|
| ST-AUTH-01 | Login with correct credentials | 200, access+refresh token pair returned |
| ST-AUTH-02 | Login with wrong password ×5 | Attempt 6 blocked by lockout (429/423) even with valid credentials; `security_events` row written |
| ST-AUTH-03 | Login with disabled/deactivated account | 401/403 regardless of correct password |
| ST-AUTH-04 | TOTP required after enrollment; wrong code | 401 with `mfa_required`/`mfa_invalid`; no token issued |
| ST-AUTH-05 | Refresh token reuse after rotation | Old refresh token rejected; `security_events` (reuse) written; rotation chain intact |
| ST-AUTH-06 | Password reset flow | Old refresh tokens revoked; reset token single-use |
| ST-AUTH-07 | Deactivate user mid-session | Existing access token rejected at next call (token_version check) |
| ST-AUTH-08 | Token with wrong `iss`/`aud` or expired | 401, no data access |
| ST-AUTH-09 | Logout | Refresh token revoked; second logout 401 |

**Authorization (`ST-AZ`)**

| ID | Test case | Expected result |
|----|-----------|-----------------|
| ST-AZ-01 | Officer accesses own-case evidence | 200 |
| ST-AZ-02 | Officer accesses evidence on unassigned case | 403 (object-scope gate on every endpoint incl. analyze) |
| ST-AZ-03 | Analyst attempts admin endpoint | 403 |
| ST-AZ-04 | Public role hits evidence/admin endpoints | 401 (token rejected) |
| ST-AZ-05 | System auditor read-only enforcement | Read OK, write 403 |
| ST-AZ-06 | Cross-tenant/user IDOR attempts (user A fetches user B's case/complaint by ID) | 403/404, no data leak |
| ST-AZ-07 | Case assignment role check moved to deps | 403 without inlined route-body bypasses (4.3) |

**RBAC (`ST-RBAC`)**

| ID | Test case | Expected result |
|----|-----------|-----------------|
| ST-RBAC-01 | Role→permission matrix matches seed data (all 9 roles × 15 domains) | No drift between code matrix and DB `role_permissions` |
| ST-RBAC-02 | Every endpoint declares its required permission | Audit: each route in app maps to a matrix entry; none missing |
| ST-RBAC-03 | Role change takes effect immediately | Permission denied/allowed on next request (no stale cache) |
| ST-RBAC-04 | Permission denial is audited | `audit_logs` row with `result=DENIED` + `security_events` severity per 4.5.2 |
| ST-RBAC-05 | Supervisor role set exactly as designed | No implicit superpowers beyond matrix |

**Database security (`ST-DB`)**

| ID | Test case | Expected result |
|----|-----------|-----------------|
| ST-DB-01 | App connects as `cix_app`; role has no DDL | DDL attempt fails at DB layer |
| ST-DB-02 | `cix_app` cannot UPDATE/DELETE/TRUNCATE `audit_logs` | SQL-level denial, even via direct connection |
| ST-DB-03 | TLS required in production mode | Non-TLS connection refused at startup/connect |
| ST-DB-04 | SQLi payloads (UNION, `OR 1=1`, comments) against search/filter | No injection: results unchanged or 400; no 500 |
| ST-DB-05 | PII columns encrypted at rest | DB dump contains ciphertext for designated columns; app reads plaintext |
| ST-DB-06 | Enum/CHECK constraints | Invalid enum value → DB error, app maps to 422 |
| ST-DB-07 | Restore of a backup passes integrity checks | amcheck + audit-chain verify clean (4.11.5) |

**File handling (`ST-FILE`)**

| ID | Test case | Expected result |
|----|-----------|-----------------|
| ST-FILE-01 | Upload EXE with `image/png` MIME | Rejected 415 (magic-byte mismatch) |
| ST-FILE-02 | Upload EICAR test string | Blocked at AV scan stage; evidence not registered |
| ST-FILE-03 | Path traversal filenames (`../../etc/passwd`, encoded) | Stored under uuid4 name inside `EVIDENCE_DIR`; no traversal |
| ST-FILE-04 | Oversized file (> 50 MB) | 413 |
| ST-FILE-05 | Empty / truncated / corrupt file | 400, no partial evidence row |
| ST-FILE-06 | Allowed type round-trip | Upload → download → bytes identical (hash match) |
| ST-FILE-07 | Disallowed extension on allowed magic type | Rejected (extension + magic must both match allowlist) |

**Evidence security (`ST-EV`)**

| ID | Test case | Expected result |
|----|-----------|-----------------|
| ST-EV-01 | Download re-verifies stored hash vs DB | Tampered file (bit flip on disk) → blocked + `critical` alert + `evidence_access` DENIED row |
| ST-EV-02 | Every access writes `evidence_access` | view/download/analyze/denied rows appear with actor, IP, request_id |
| ST-EV-03 | Custody transfer lifecycle | Transfer → confirm (`received_at`) → chain record; SEALED evidence cannot transfer |
| ST-EV-04 | Analyze requires `forensic_examiner` | 403 for other roles; `evidence_examinations` row created |
| ST-EV-05 | Nightly re-hash job finds corruption | Mismatch reported to `security_events`; affected evidence quarantined |
| ST-EV-06 | Evidence number uniqueness | `EV-YYYY-NNNNNN` unique, monotonic per year |

**Input validation (`ST-INPUT`)**

| ID | Test case | Expected result |
|----|-----------|-----------------|
| ST-INPUT-01 | Unknown field in any write schema | 422 (`extra="forbid"` enforced globally) |
| ST-INPUT-02 | Oversized strings / wrong types | 422 |
| ST-INPUT-03 | Invalid enum values | 422 |
| ST-INPUT-04 | Malformed JSON body | 400/422, sanitized error (no stack trace) |
| ST-INPUT-05 | Unicode / bidi-override payloads in names/descriptions | Stored safely; rendered inert (4.8.6) |
| ST-INPUT-06 | Null/missing required fields | 422 |

**Session management (`ST-SESS`)**

| ID | Test case | Expected result |
|----|-----------|-----------------|
| ST-SESS-01 | Refresh rotation | Each refresh issues new pair; old refresh invalid immediately |
| ST-SESS-02 | Reuse detection | Reused token → chain flagged + `security_events`; session revoked |
| ST-SESS-03 | Concurrent sessions for same user | Both valid until per-user limits; logout of one device kills only that session (refresh token id-based) |
| ST-SESS-04 | Reset password kills all sessions | token_version bump revokes all refresh tokens (existing behavior + version check) |
| ST-SESS-05 | Idle/absolute TTLs | Access token expires ≤ 60 min; refresh ≤ 7 days |
| ST-SESS-06 | Deactivation kills live sessions | token_version check on every authenticated call |

**Configuration security (`ST-CONFIG`)**

| ID | Test case | Expected result |
|----|-----------|-----------------|
| ST-CONFIG-01 | Missing required secret in production | Startup aborts with named list of missing vars |
| ST-CONFIG-02 | `ENV=production` exposes `/docs` | 403/404 (allow-list enforced) |
| ST-CONFIG-03 | Config dump/logging redaction | No secret value appears in logs; names + set/unset only |
| ST-CONFIG-04 | Default `DATABASE_URL` removed | No known-credential path exists |
| ST-CONFIG-05 | Rate-limit storage Redis in prod | Two-worker shared limiting (aggregate 429) |
| ST-CONFIG-06 | Key rotation (dual-read window) | Old data decrypts during rotation; new writes use new key |

### 4.12.3 Validation checklist (sign-off gate for Phase 4 implementation)

- [ ] All ST-* cases executed against the current build; failures tracked by ID
- [ ] No CRITICAL or HIGH findings open (4.8.14 severity table)
- [ ] Regression suite (current 126 tests + new security tests) fully green
- [ ] `pip-audit` clean (backend) with documented accepted risks; `npm audit` clean
- [ ] Tamper/restore drills executed per 4.11.7 and recorded
- [ ] Every audit event type from 4.5 taxonomy has a passing test
- [ ] Manual review sign-off for: login flow, evidence download, custody transfer, RBAC matrix vs code
- [ ] Frontend build (`npm run build`) and backend boot under `ENV=production` verified
- [ ] Security acceptance criteria (4.12.4) all met

### 4.12.4 Security acceptance criteria (definition of done)

The system is release-ready when **all** of the following hold:

1. **Auth**: lockout + TOTP active; deactivation revokes live tokens within one request; refresh reuse detected and alerted.
2. **Authorization/RBAC**: every endpoint's permission requirement is declared in the central matrix; no inlined role checks remain; denials are audited with `result=DENIED`.
3. **Database**: app runs as `cix_app` (no audit DML); TLS enforced in prod; PII/evidence encrypted at rest; backup restore passes integrity verification.
4. **Evidence**: custody chain + access history complete for all actions; download re-verifies hashes; tamper triggers quarantine + critical alert.
5. **Input/file**: `extra="forbid"` global; magic-byte + AV pipeline on upload; traversal and size abuse blocked with sanitized errors.
6. **Configuration**: no hardcoded secrets; prod fails closed; docs gated; secrets redacted in logs.
7. **Dependencies**: no known CVEs in the running stack (documented accepted risks only); CI gates enforced.
8. **DR**: RPO/RTO targets met in a quarterly drill; restore runbooks executed and current.
9. **Observability**: request_id correlates logs, audit, and errors; no 500 body leaks stack traces.

---

## PART 4.13 — PHASE 4 FINAL REVIEW: IMPLEMENTATION ROADMAP

Synthesizes 4.1–4.12 into an ordered, dependency-aware execution plan. **Design only — pending approval; nothing is implemented by this document.**

Priorities: **P0 Critical** (must ship before any production exposure), **P1 High**, **P2 Medium**, **P3 Future**.

### P0 — Critical security fixes

| # | Task | Files affected | Dependencies | Risk | Testing requirements | Rollback plan |
|---|------|----------------|--------------|------|----------------------|---------------|
| 4.13.1 | **Fail-closed config: remove hardcoded `DATABASE_URL` default + secret validation** | `backend/app/core/config.py`, `.env.example` | none | LOW (config-only) | ST-CONFIG-01/04; suite green | Revert commit; keep old default locally in `.env` only | **DONE** |
| 4.13.2 | **Failed-login lockout + exponential backoff** | `services/auth.py`, `core/deps.py` or lockout service, new `security_events` table (migration), schemas | 4.13.1 (config), migration infra | MEDIUM (auth behavior change) | ST-AUTH-02; lockout tests; 126-suite regression | Feature-flag lockout off; migration has downgrade (AGENTS.md convention) | **DONE** |
| 4.13.3 | **MFA (TOTP) enrollment + verify** | `services/auth.py`, `schemas/auth.py`, `core/security.py`, `api/v1/auth.py`, new `mfa_secrets` table | 4.13.2 | MEDIUM | ST-AUTH-04; enrollment + verify tests | Per-user disable flag; migration downgrade | **DONE** |
| 4.13.4 | **Token version revocation (deactivation/reset kills live JWTs)** | `services/auth.py`, `core/deps.py`, `users` (token_version), `api/v1/admin_users.py` | migration | MEDIUM | ST-AUTH-07, ST-SESS-04/06 | Keep token_version=0 fallback during rollout | **DONE** |
| 4.13.5 | **Evidence custody + access history (4.7 data model + workflow)** | `db/models/evidence.py`, new `evidence_access`/`evidence_custody`/`evidence_examinations`, `services/evidence.py`, `api/v1/evidence.py`, migration | migration infra | MEDIUM (schema change) | ST-EV-01..06; download re-verify tests | Migration downgrade; access logging non-blocking (audit first, enforce later) | **DONE** |
| 4.13.6 | **Upload magic-byte verification + AV pipeline (ClamAV)** | `api/v1/evidence.py`, `services/evidence.py`, new `services/scanner.py`, config | none | LOW-MEDIUM | ST-FILE-01/02/07; EICAR + spoof tests | AV endpoint failure → fail-open to allowlist-with-scan-pending status; magic-byte check always-on | **DONE** |
| 4.13.7 | **Dependency remediation (4.10)**: drop unused legacy deps, pin `python-jose[cryptography]`, refresh backend pins + lockfile | root `requirements.txt`, `backend/requirements.txt`, `requirements.lock` | none | LOW (dead deps) | `pip-audit` clean; 126-suite + dashboard collector smoke | git revert of requirements files; old pins recoverable | **DONE** |

**Wave 1 implementation notes (approved 2026-08-20):**

- All P0 tasks implemented and verified: full backend suite **155 passing** (126 regression + 29 new security tests across `test_security_config.py` (7), `test_auth_security.py` (7), `test_evidence_security.py` (6), `test_file_security.py` (9)).
- `python-jose` was replaced by **`PyJWT[crypto]==2.13.0`** instead of pinning `python-jose[cryptography]`: python-jose's `ecdsa` dependency is unconditional (the `[cryptography]` extra only adds), and ecdsa has no fixed release for PYSEC-2026-1325. `core/security.py` uses only `jwt.encode`/`jwt.decode` (HS256) — PyJWT is a drop-in. Migrations 010→011→012.
- 4.13.7 deviates from the roadmap on `nltk`/`pillow`: they are **not** dead — `nltk` is a transitive requirement of `textblob` (`processing/sentiment_analysis.py`) and `pillow` of `matplotlib` (dashboard). They were **bumped to fixed versions** (`nltk==3.10.0`, `pillow==12.3.0`, `setuptools==83.0.0`) instead of removed; only the truly-dead `GitPython`/`gitdb`/`smmap` chain was dropped. `pip-audit` clean on both requirement files.
- No `requirements.lock` file exists; both requirement files are fully `==`-pinned and serve as the lockfile.
- Dashboard collector smoke (4.13.7 testing requirement) could not run: no Python 3.11 environment with the dashboard stack exists on this machine (only 3.14, deps absent). Verified statically: zero imports of removed packages; `textblob` accepts `nltk>=3.9` (3.10.0 OK).

### P1 — High priority improvements

| # | Task | Files affected | Dependencies | Risk | Testing requirements | Rollback plan |
|---|------|----------------|--------------|------|----------------------|---------------|
| 4.13.8 | **Central permission registry + RBAC matrix in deps** | `core/deps.py`, new `permissions.py`, `roles`/`permissions`/`role_permissions` tables + seed, all routers (remove inlined checks) | 4.13.4 | MEDIUM-HIGH (broad surface) | ST-AZ-*, ST-RBAC-01..05; per-route permission audit | Keep old deps as deprecated shims behind flag; migrate routes incrementally |
| 4.13.9 | **User lifecycle (APPROVED→ACTIVE→SUSPENDED→DISABLED)** | `models/users.py`, `api/v1/admin_users.py`, `services/auth.py` | 4.13.8 | MEDIUM | ST-AUTH-03; lifecycle transition tests | Status column with defaults preserving current behavior |
| 4.13.10 | **Audit extensions (`result`/`severity`/`retention_expires_at`) + request_id middleware** | `models/audit.py`, `services/audit.py`, new middleware, `main.py`, migration | 4.13.1 | MEDIUM | ST-CONFIG-03; correlation tests (log=audit=error share ID) | request_id middleware additive; columns nullable at first |
| 4.13.11 | **DB roles (`cix_app`/`cix_migrator`/`cix_readonly`) + TLS enforcement + schema split** | `db/session.py`, migration + provisioning script, `core/config.py` | 4.13.1 | MEDIUM | ST-DB-01..03; role-denial tests | Provisioning script reversible; `cix_app` grants documented per table |
| 4.13.12 | **At-rest encryption tiers (PII columns + evidence files)** | `models/complaints.py`, `services/evidence.py`, new `core/crypto.py`, config | 4.13.11, 4.13.1 | MEDIUM-HIGH | ST-DB-05; round-trip + rotation tests (ST-CONFIG-06) | Dual-read (plaintext + v1) during rollout; key versions keep old data readable |
| 4.13.13 | **Backup & DR implementation (4.11)** | deploy scripts (`scripts/dr/`), pgBackRest/Barman config, backup job definitions | 4.13.11 | MEDIUM | 4.11.7 drills (weekly DB, monthly evidence, quarterly full) | Disable jobs + keep manual runbook; no schema impact |
| 4.13.14 | **Global error handler + structured logging** | `main.py`, `core/logging.py`, new exception handler, `core/metrics.py` | 4.13.10 | LOW | ST-INPUT-04; no-traceback + request_id assertions | Handler registered last in middleware stack (additive) |
| 4.13.15 | **JWT hardening (iss/aud claims)** | `core/security.py`, `core/deps.py` | 4.13.4 | LOW | ST-AUTH-08 | Issue new tokens immediately; old tokens expire naturally ≤ 60 min |

### P2 — Medium improvements

| # | Task | Files affected | Dependencies | Risk | Testing requirements | Rollback plan |
|---|------|----------------|--------------|------|----------------------|---------------|
| 4.13.16 | **`extra="forbid"` across all write schemas** | `schemas/*.py` (base model) | none | LOW | ST-INPUT-01; schema-wide unit test | Base-class revert |
| 4.13.17 | **Docs gating in production** | `main.py` (docs allow-list), config | 4.13.1 | LOW | ST-CONFIG-02 | Config flag revert |
| 4.13.18 | **Redis rate-limit storage** | `core/rate_limit.py`, config | none | LOW | ST-CONFIG-05; two-worker 429 test | Fall back to in-memory via env |
| 4.13.19 | **HSTS + header fine-tuning** | `core/security.py` | TLS termination in place | LOW | header assertions | Middleware revert |
| 4.13.20 | **Security test suite execution + CI gate (4.12)** | `backend/tests/`, CI config (new), docs | all P0/P1 above | LOW (process) | All ST-* cases; checklist sign-off (4.12.3) | CI gate can be skipped per-release with approval |
| 4.13.21 | **Login history + session review UI (admin)** | `models/login_history.py`, `api/v1/admin_users.py`, React page | 4.13.9, 4.13.10 | LOW | ST-SESS-*; UI smoke | Additive endpoint/page |

### P3 — Future improvements

| # | Task | Files affected | Dependencies | Risk | Testing requirements | Rollback plan |
|---|------|----------------|--------------|------|----------------------|---------------|
| 4.13.22 | **Secret manager integration (Vault/AWS) via `SecretProvider`** | `core/secrets.py`, `core/config.py` | 4.13.1 | MEDIUM | ST-CONFIG-01 with vault backend; rotation drill | Env fallback path kept |
| 4.13.23 | **Legacy SQLite → PG import + archive** | migration + `scripts/` import tool, dashboard read path | 4.13.11 | MEDIUM | Data-parity checks + dashboard smoke | Original `.db` files archived untouched |
| 4.13.24 | **Log shipping/aggregation (JSON logs → ELK/Loki)** | `core/logging.py`, deploy config | 4.13.14 | LOW | log-format assertions | Forwarder off switch |
| 4.13.25 | **SAST (semgrep) + DAST in CI** | CI config, `semgrep.yml` rules | 4.13.20 | LOW | scan gates green | Gate bypass per-review |
| 4.13.26 | **Automated DR drill orchestration** | `scripts/dr/`, CI | 4.13.13 | LOW | drill reports recorded | Manual runbook fallback |
| 4.13.27 | **Password expiry + self-service password change** | `services/auth.py`, React page | 4.13.9 | LOW | ST-AUTH-06 extension | Feature flag |
| 4.13.28 | **API keys for machine-to-machine / external collector auth** | new `api_keys` table, deps | 4.13.8 | MEDIUM | key-scoped permission tests | Disable per key |

### 4.13.29 Execution order & gates

1. **Wave 1 (P0)**: 4.13.1 → 4.13.7, then 4.13.20 CI gate must pass before Wave 2.
2. **Wave 2 (P1)**: 4.13.10 (correlation first — everything audits/logs through it) → 4.13.8 → 4.13.9 → 4.13.15 → 4.13.11 → 4.13.12 → 4.13.13 → 4.13.14.
3. **Wave 3 (P2)**: 4.13.16 → 4.13.17 → 4.13.18 → 4.13.19 → 4.13.21.
4. **Wave 4 (P3)**: as prioritized by operations needs.
5. **Release gate**: Security acceptance criteria (4.12.4) fully met + validation checklist (4.12.3) signed off.

**Roadmap approved 2026-08-20; Wave 1 (P0: 4.13.1–4.13.7) implemented and green.** Wave 2 (P1) requires the Wave 1 CI gate (4.13.20, `.github/workflows/ci.yml`) to pass plus user approval.