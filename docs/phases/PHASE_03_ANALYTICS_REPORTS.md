# PHASE 03 — ANALYTICS, REPORTS, MONITORING + REACT WEB

**Status:** COMPLETE
**Date:** 2026-08-20
**Depends on:** Phase 02

---

## Objective

Stand up the admin analytics/reporting API, expose Prometheus monitoring metrics, and ship the first React web console (replacing the read-only Streamlit chart pages).

---

## What Was Built

### Backend — Analytics API (blueprint §4.2)

Admin-only KPI endpoints, all time-boxed (`days` query param, default 30, capped at 365):

| Endpoint | Returns |
|----------|---------|
| `GET /api/v1/analytics/complaints` | total, status funnel, 15-category breakdown, 30-day daily trend |
| `GET /api/v1/analytics/cases` | open/closed counts, MTTR (days), by category, by priority, SLA target |
| `GET /api/v1/analytics/iocs` | total, new-in-window rate, by type, by severity, daily trend |
| `GET /api/v1/analytics/officers` | per-officer assigned/open/resolved/SLA hit rate (SLA = closed within 30 days) |

- `AnalyticsService` — SQL aggregate queries (GROUP BY status/category/type/severity) + Python bucketing for daily trends (cross-dialect: works on SQLite tests and PostgreSQL prod).
- All endpoints use `require_admin_role` + `ADMIN_RATE_LIMIT` slowapi decorator.

### Backend — Report Export (blueprint §4.2)

- `POST /api/v1/reports` — generate `complaints_csv` / `iocs_csv` exports into `storage/reports/<uuid>.csv` (synchronous in-process job — documented deviation from the blueprint's Celery task; no worker infra in this repo yet).
- `GET /api/v1/reports` — list exports (admin).
- `GET /api/v1/reports/{id}/download` — download the CSV (admin), 404/409/410 handled.
- `Report` model (status PENDING/DONE/FAILED, params, row_count, error) + migration `010_reports.py`.
- Audit records on generate + download.

### Monitoring (blueprint §5.3)

- `GET /metrics` — Prometheus text exposition via `prometheus-client`.
  - `http_requests_total` (method, status), `http_request_duration_seconds` histogram.
  - DB pool gauges (`db_pool_size`, checked-in/checked-out) refreshed per request.
- `MetricsMiddleware` skips `/metrics` itself so it doesn't self-report.
- `prometheus-client==0.26.0` added to `backend/requirements.txt`.

### Frontend — React Web Console (blueprint §5.3 / roadmap)

- Vite + React + TypeScript scaffold in `frontend/` (`npm run dev` with `/api` proxy → `http://localhost:8000`).
- `src/lib/api.ts` — typed API client with access-token header injection + automatic refresh-token rotation.
- `src/lib/auth.tsx` — auth context (`login`/`logout`/`me`), token storage in `localStorage`.
- Pages: `Login`, `Dashboard` (KPI cards, category/status/type/severity distributions, officer performance table), `Cases` (case list table with status pills).
- Protected routing with `react-router-dom`; admin/system_auditor land on Dashboard, officers on Cases.

---

## Tests

- `test_analytics.py` (5): RBAC 403 for officers, complaint KPIs (funnel/categories/trend), case KPIs (MTTR, closed count, by category/priority), IOC KPIs (types/severity/new-in-window), officer KPIs (resolved, SLA 100%).
- `test_reports.py` (5): RBAC, generate + download complaints CSV, generate IOC CSV, invalid report type → 400, missing report → 404.
- `test_metrics.py` (2): `/metrics` content + request counting.

**Suite total: 126 passing** (114 from Phase 02 + 12 new).

---

## Files Produced

### Backend
- `backend/app/services/analytics.py` — KPI query service
- `backend/app/api/v1/analytics.py` — analytics router
- `backend/app/services/reports.py` — CSV report generation service
- `backend/app/api/v1/reports.py` — report router
- `backend/app/db/models/reports.py` — Report model
- `backend/app/core/metrics.py` — Prometheus metrics + middleware
- `backend/app/models/enums.py` — added `ReportStatus`, `REPORT_TYPES`
- `backend/app/core/config.py` — added `REPORT_DIR`
- `backend/alembic/versions/010_reports.py` — reports table migration
- `backend/tests/test_analytics.py`, `backend/tests/test_reports.py`, `backend/tests/test_metrics.py`

### Frontend
- `frontend/vite.config.ts` — dev proxy to backend
- `frontend/src/lib/api.ts` — typed API client + token refresh
- `frontend/src/lib/auth.tsx` — auth provider/context
- `frontend/src/pages/Login.tsx`, `frontend/src/pages/Dashboard.tsx`, `frontend/src/pages/Cases.tsx`
- `frontend/src/App.tsx` — router + protected layout

---

## Deviations from Blueprint

- Report export is synchronous (in-process) instead of a Celery task — no worker infra exists yet; the `Report` model keeps a `status` field so it can move to a queue later without API changes.
- `/metrics` uses `prometheus-client` directly rather than `prometheus-fastapi-instrumentator` for a lighter dependency footprint.