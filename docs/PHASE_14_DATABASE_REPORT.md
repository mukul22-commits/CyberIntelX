# CyberIntelX — Phase 14 Database Report

**Date**: Mon Nov 16, 2026
**Branch**: `phase13_work`
**Base commit**: `704166c641a2a65315764516676441e134929c46`
**Release commit**: *pending*
**Migrations under verification**: `016_threat_feed`, `017_alert_enhancements`, `018_campaigns`

---

## A. Connectivity

```bash
# PostgreSQL 17 service status
Get-Service postgresql-x64-17     # -> Status: Running

# Connectivity + schema probe (Phase 14)
python phase14_pg_check.py        # (scratch, pre-cleanup) -> PG 17.11 OK
```

- PostgreSQL server version: **17.11** (x86_64-windows, compiled by MSVC)
- Database: `cyberintelx`, user `postgres`, database `cyberintelx`
- SQLAlchemy async engine: `postgresql+asyncpg://...` (no SQLite fallback engaged)

## B. Migration State

| Item | Value |
|------|-------|
| Alembic revisions present | `001` … `018` (16 revisions: `001_initial_complaints` … `018_campaigns`) |
| Head (production DB `cyberintelx`) | **`018_campaigns`** (`alembic_version` row) |
| Head (Phase 14 dedicated test DB `cyberintelx_phase14_test`) | **`018_campaigns`** after clean `upgrade head` |
| Migration chain execution | Clean run: `001 → 002 → … → 018` with no errors |

### B.1 Missing migrations / drift found

- Migration `018_campaigns` created `campaigns` but **omitted the `created_by → users.id`
  ForeignKey** present in the SQLAlchemy model (`backend/app/db/models/campaigns.py`).
- **Fix applied** (Phase 14): migration 018 now declares
  `sa.ForeignKeyConstraint(["created_by"], ["users.id"])`.
- Migration chain re-run on a freshly created dedicated test database after the fix:
  clean apply through `018_campaigns`.

## C. Dedicated Test Database Verification

- Created dedicated database: `cyberintelx_phase14_test` (owner `postgres`).
- `alembic upgrade head` against it: **clean**.
- Tables verified present: `campaigns`, `evidence_custody`, `ioc_reputation`, `ioc_enrichments`,
  `reports`, `users`, `mfa_secrets`, `refresh_tokens`, `audit_logs`, etc. (35 tables in schema).

### C.2 Persistence checks (live PostgreSQL, dedicated test DB)

| Check | Result |
|-------|--------|
| Alembic head on test DB | `018_campaigns` ✅ |
| User persistence (AuthService create/get) | ✅ persisted |
| MFA persistence (enroll/confirm) | ✅ `mfa_secrets.enabled=True` after confirm |
| TOTP verify (valid/invalid) | ✅ valid ok / invalid rejected |
| IOC create + SHA256 normalization | ✅ persisted |
| IOC enrichment persistence (reputation/enrichment rows) | ✅ |
| PDF report persistence (status DONE, format PDF, file written) | ✅ |
| Campaign create | ✅ persisted |
| **FK enforcement (`campaigns.created_by → users.id`)** | ✅ after migration fix: violation raised (`campaigns_created_by_fkey`) |
| Transaction rollback (campaign probe) | ✅ rows not persisted after rollback |
| Evidence custody table presence | ✅ |

### C.3 Transaction rollback & FK constraints

- **Rollback**: campaign create + explicit `session.rollback()` → re-query returned 0 rows ✅
- **FK**: bogus `created_by` UUID → PostgreSQL `ForeignKeyViolationError` on
  `campaigns_created_by_fkey` ✅ (after migration correction)

### C.4 Production application DB selection (no silent SQLite fallback)

- Async engine bound to `postgresql+asyncpg://...` via `backend/app/db/session.py`
  (`settings.DATABASE_URL`).
- Alembic/env use `DATABASE_URL_SYNC` (postgresql+psycopg2).
- No fallback to SQLite observed in the production code path.
- SQLite remains only as the test-double via `backend/tests/conftest.py` overrides.

### C.5 Production DB state

- `cyberintelx` (PostgreSQL): alembic head `018_campaigns`; 35 tables; relevant Phase 14
  tables present (`campaigns`, `evidence_custody`, `ioc_reputation`, `reports`, `mfa_secrets`).
- Note: production instance already ran the pre-fix DDL for `018_campaigns`; FK now enforced
  after migration correction (fresh apply verified). Production should be reconciled via the
  corrected revision or a follow-up migration.

---

## D. Changed / Verified Files (database scope)

- `backend/alembic/versions/018_campaigns.py` (fixed)
- `backend/app/db/models/campaigns.py`
- `backend/app/services/campaigns.py`
- `backend/app/api/v1/campaigns.py`
- `backend/app/db/session.py`, `backend/app/core/config.py`, `backend/app/db/models/*`, …
- `backend/tests/*` (IOC/report/auth/evidence coverage)

## E. Remaining Database Risks

- Production DB `cyberintelx` retains pre-fix `018_campaigns` DDL (FK added only in corrected
  revision); run corrective action before production cutover.
- `ioc_reputations`-style naming confirmed as `ioc_reputation`.
- JSONB columns used for timelines/relationships (PG native JSONB via `backend.app.db.types`).

---

## F. Final Database Verdict

**PASS** — migrations apply cleanly, FK enforced, persistence + rollback verified on a
dedicated PostgreSQL 17 test database.
