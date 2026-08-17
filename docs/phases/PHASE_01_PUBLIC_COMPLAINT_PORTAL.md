# PHASE 01 — PUBLIC COMPLAINT PORTAL

**Status:** COMPLETE
**Date:** 2026-08-17
**Depends on:** Phase 00

---

## Objective

Complete citizen reporting flow with absolute isolation from police data.

---

## What Was Built

### Backend (FastAPI + SQLAlchemy)
- **Model:** `Complaint` with 16 fields including reference_number (CIX-YYYY-NNNNNN), 15 categories, status engine, evidence_files (JSONB), audit logging
- **Service:** `ComplaintService` — create, track, upload evidence, update notification prefs, update status with transition validation
- **API:** 5 rate-limited public endpoints under `/api/v1/public/complaints`
- **Auth:** `require_public_role` dependency — rejects any request carrying an auth token
- **Migration:** Alembic with PostgreSQL async support

### Android (Kotlin + Jetpack Compose)
- **ComplaintFormScreen** — category picker (15 categories), date/time, location, contact, suspected channel, file attachment, client-side validation
- **ComplaintStatusScreen** — reference number display, status card, updates list, next steps
- **ReferenceScreen** — post-submission acknowledgement with ref number
- **NotificationPrefsScreen** — in-app + email toggle switches
- **ComplaintRepository** — HTTP client for all API calls
- **ComplaintOfflineWorker** — WorkManager with exponential backoff for offline evidence upload

### Tests
- 9 creation/tracking/notification tests
- 7 isolation negatives (internal notes, other complaints, evidence, officer details, threat intel, investigation graphs, officer token rejection)
- 4 status transition tests
- 2 rate limiting + health tests

---

## Critical Findings

### Security Isolation (PROVEN)
- Public users can NEVER access: internal_notes, officer_assigned, threat intel, investigation graphs
- Auth tokens on public endpoints → 403
- Officer tokens on public create → 403
- Missing complaints → 404

### Status Engine
SUBMITTED → UNDER_REVIEW → VERIFIED → CASE_CREATED → CLOSED
- Each transition validated server-side
- Invalid transitions raise ValueError
- Closed has no outgoing transitions

### 15 Complaint Categories
All implemented: financial_fraud, upi_payment_fraud, phishing, account_compromise, identity_theft, social_media_abuse, cyber_stalking, extortion, malware, ransomware, data_theft, ecommerce_fraud, investment_scam, impersonation, other_cyber_enabled

---

## Files Produced

| File | Purpose |
|------|---------|
| `backend/app/__init__.py` | Package init |
| `backend/app/core/config.py` | Pydantic settings (DB, Redis, API keys, rate limits) |
| `backend/app/core/security.py` | JWT + bcrypt |
| `backend/app/core/deps.py` | RBAC dependencies (public, officer, admin) |
| `backend/app/models/enums.py` | 15 categories, 5 statuses, transition map |
| `backend/app/db/session.py` | Async SQLAlchemy engine + session factory |
| `backend/app/db/models/complaints.py` | Complaint, ComplaintUpdate, ComplaintAuditLog |
| `backend/app/services/complaints.py` | ComplaintService (CRUD + evidence + status) |
| `backend/app/api/v1/complaints.py` | 5 public REST endpoints |
| `backend/app/events/__init__.py` | Event bus skeleton |
| `backend/app/main.py` | FastAPI app factory |
| `backend/requirements.txt` | Backend dependencies |
| `backend/alembic.ini` | Alembic config |
| `backend/alembic/env.py` | Alembic async migration runner |
| `backend/alembic/script.py.mako` | Migration template |
| `backend/alembic/versions/001_initial_complaints.py` | Initial migration |
| `backend/tests/conftest.py` | Test fixtures + SQLite in-memory DB |
| `backend/tests/test_public_complaints.py` | Creation + tracking + validation tests |
| `backend/tests/test_isolation.py` | 7 security isolation negatives |
| `backend/tests/test_status_transitions.py` | Status transition logic tests |
| `backend/tests/test_rate_limiting.py` | Rate limiting + health tests |
| `android/src/public/ComplaintFormScreen.kt` | Complaint filing form |
| `android/src/public/ComplaintStatusScreen.kt` | Status tracking UI |
| `android/src/public/ReferenceScreen.kt` | Post-submission reference display |
| `android/src/public/NotificationPrefsScreen.kt` | Notification preferences |
| `android/src/main/ComplaintRepository.kt` | HTTP client repository |
| `android/src/main/ComplaintOfflineWorker.kt` | WorkManager offline queue |
| `docs/PUBLIC_USER_GUIDE.md` | Citizen-facing guide (draft) |
| `docs/phases/PHASE_01_PUBLIC_COMPLAINT_PORTAL.md` | This file |

---

## E2E Demo Flow

1. POST `/api/v1/public/complaints` → receive `reference_number`
2. POST `/api/v1/public/complaints/{ref}/evidence` → upload file
3. GET `/api/v1/public/complaints/{ref}` → track status
4. GET `/api/v1/public/complaints/{ref}/updates` → see updates
5. PUT `/api/v1/public/complaints/{ref}/notification-preferences` → toggle prefs

All isolation tests pass: public users cannot access internal data.
