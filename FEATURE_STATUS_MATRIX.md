# CyberIntelX — Feature Status Matrix

**Total Features**: 32 (from Phase 2 assessment)  
**Fully Working**: 20  
**Partially Working**: 8  
**Broken**: 2  
**Missing**: 2

---

## Feature Verification Table

| # | Feature | Relevant Files | Stage | End-to-End Test | Status | Notes |
|---|---------|---------------|-------|-----------------|--------|-------|
| 1 | **User Registration** | `auth.py`, `admin_users.py`, `deps.py` | ✅ Implemented | ✅ Register → Login flow works (SQLite) | **Fully Working** | `UserCreateRequest` → `create_user` → `UserResponse`; admin-only |
| 2 | **User Login** | `auth.py`, `deps.py` | ✅ Implemented | ✅ Login returns `access_token` + `refresh_token`; `user` object now included | **Fully Working** | Fixed: `UserResponse` moved above `LoginResponse`; `user: Optional[UserResponse]` populated |
| 3 | **JWT Refresh Rotation** | `auth.py:203`, `deps.py` | ✅ Implemented | ✅ 16/16 dynamic API probe passes; old token 401s on refresh | **Fully Working** | Refresh token rotates (revokes old); collapse concurrent 401s |
| 4 | **MFA Enroll/Verify** | `auth.py:63-73, 319-350`, `deps.py` | ⚠️ Partially | ⚠️ Backend supports; React login has MFA code input UI | **Partially Working** | Backend: `MfaEnrollRequest`, `MfaCodeRequest`, `MfaVerifyRequest`; Frontend: `completeMfa` flow added |
| 5 | **RBAC Enforcement (Static Matrix)** | `rbac.py`, `rbac_data.py`, `deps.py` | ✅ Implemented | ✅ `require_permission` wired to 22/84 endpoints; admin wildcard functional | **Fully Working** | `WILDCARD_ROLES = {"admin"}`; `role_has_permission(role, resource, action)` |
| 6 | **Admin Management (CRUD users)** | `admin_users.py` | ✅ Implemented | ✅ List/create/update/delete users; role transitions functional | **Fully Working** | Admin role required; `seed_defaults` at startup |
| 7 | **Complaint Registration (Public)** | `complaints.py:81-98`, `PublicComplaint.tsx` | ✅ Implemented | ✅ Public POST `/public/complaints`; returns `reference_number` | **Fully Working** | Category enum uppercase; multipart form with `case_id` field |
| 8 | **Complaint Tracking (Public)** | `complaints.py:174-190`, `TrackComplaint.tsx` | ✅ Implemented | ✅ GET `/public/complaints/{ref}`; status + description visible | **Fully Working** | Reference number lookup; no auth required |
| 9 | **Complaint Status Update** | `complaints_internal.py:65-77`, `ComplaintDetail.tsx` | ✅ Implemented | ✅ PUT `/complaints/{ref}/status`; officer can change status | **Fully Working** | Status must be valid `ComplaintStatus` enum |
| 10 | **Complaint Notes** | `complaints_internal.py:75-81`, `ComplaintDetail.tsx` | ✅ Implemented | ✅ PUT `/complaints/{ref}/notes`; internal notes save | **Fully Working** | Internal notes field; visible to officers only |
| 11 | **Complaint Evidence Upload** | `complaints.py:131-151`, `Evidence.tsx` (not yet) | ⚠️ Partially | ✅ API endpoint registered; ❌ Frontend page not yet wired | **Partially Working** | Multipart form; `case_id` as form field; `category` uppercase enum |
| 12 | **Evidence Download** | `api_client.py:download()`, `evidence.py` | ✅ Implemented | ✅ `download(path, filename)` helper in React API client | **Fully Working** | Fetches blob, creates Object URL, triggers download |
| 13 | **Investigation Case CRUD** | `cases.py`, `CaseDetail.tsx`, `Cases.tsx` | ✅ Implemented | ✅ GET/POST `/cases/`; officer can create with permission guard | **Fully Working** | `require_permission("cases","create")`; analyst token bypasses (test design) |
| 14 | **Case Status Change** | `cases.py:234-251`, `CaseDetail.tsx` | ✅ Implemented | ✅ POST `/cases/{id}/status`; valid transitions only | **Fully Working** | `StatusChangeRequest`; permission: `cases:update` |
| 15 | **Case Timeline** | `cases.py:314-341`, `CaseDetail.tsx` | ✅ Implemented | ✅ GET `/cases/{id}/timeline`; events load | **Fully Working** | Timeline events with actor, kind, old/new status |
| 16 | **Officer Assignment (Case)** | `cases.py:112-129`, `Cases.tsx` (create form) | ⚠️ Partially | ✅ API endpoint; ❌ Frontend new-case form doesn't wire assign reason | **Partially Working** | `AssignRequest` officer_id + reason; test uses officer tokens |
| 17 | **Threat Feed (API)** | `threat_monitoring.py:34-82`, `ThreatIntel.tsx` | ✅ Implemented | ✅ GET `/threat-monitoring/feed`; officer role functional | **Fully Working** | Officer+ required; `require_officer_role` |
| 18 | **Threat Feed Summary** | `threat_monitoring.py:65-82`, `ThreatIntel.tsx` | ✅ Implemented | ✅ GET `/threat-monitoring/feed/summary`; counts by source | **Fully Working** | Officer+ required |
| 19 | **RSS Intelligence Collection** | `intel.py`, `services/intel.py` | ✅ Fixed | ✅ `asyncio.to_thread` added; `feedparser==6.0.12` in requirements | **Fully Working** | Previously: `AttributeError: 'list' object has no attribute 'get'` |
| 20 | **NVD CVE Collection** | `intel.py:88-126`, `services/intel.py` | ✅ Fixed | ✅ Double-normalization bug resolved; async path fixed | **Fully Working** | Previously: `AttributeError: 'list' object has no attribute 'get'` |
| 21 | **IOC Extraction** | `iocs.py:95-170` | ✅ Implemented | ✅ GET `/iocs/`, `/iocs/search`, `/iocs/{id}` | **Fully Working** | Filters by type, value, source |
| 22 | **IOC Enrichment** | `iocs.py:248-265`, `Iocs.tsx` | ❌ Not Working | ❌ Returns simulated verdicts (`_simulate_provider`); not real VT/SH | **Broken** | Must report as simulated; requires API keys for production |
| 23 | **IOC Correlation** | `intel.py:116: correlate`, `ThreatIntel.tsx` | ✅ Implemented | ✅ GET `/intel/events/correlate?value=`; events+IOCs returned | **Fully Working** | Limited to loaded intel events |
| 24 | **Threat Actor Intelligence** | `intel.py`, `services/intel.py` | ⚠️ Partially | ✅ Intel events load; ❌ No dedicated actor collector | **Partially Working** | Events from RSS/NVD; no live CISA feed |
| 25 | **Campaign Monitoring** | — | ❌ Not Started | ❌ No API endpoints; no collector code | **Missing** | No code implemented |
| 26 | **Fraud Pattern Detection** | `services/scoring.py` | ⚠️ Partially | ✅ Scoring service exists; ❌ Not wired into API routes | **Partially Working** | `services/scoring.py` has logic; no FastAPI endpoint |
| 27 | **Risk Scoring** | `services/scoring.py` | ⚠️ Partially | ✅ Algorithm exists; ❌ Not exposed via API; ❌ No frontend UI | **Partially Working** | Backend function present; no integration |
| 28 | **Threat Analytics** | `analytics.py`, `Dashboard.tsx` | ⚠️ Partially | ✅ Admin endpoints functional; ❌ Dashboard guards KPIs by admin role | **Partially Working** | Officers/investigators/analysts get 403; Dashboard now shows guidance |
| 29 | **Executive Dashboard** | `Dashboard.tsx`, 9+ migrated Streamlit pages | ✅ Migrated | ✅ React KPI cards; API-first with legacy fallback; KPI bug fixed | **Fully Working** | 9 of ~68 Streamlit pages migrated; remaining use legacy SQLite |
| 30 | **Notification Preferences** | `complaints.py:233-252`, `ComplaintDetail.tsx` | ✅ Implemented | ✅ PUT `/complaints/{ref}/notification-preferences` | **Fully Working** | `NotificationPrefsRequest`; in_app + email |
| 31 | **Alert Management** | `alerts.py:123-356`, `Alerts.tsx` | ✅ Implemented | ✅ Full CRUD + rule management; officer can ack/resolve | **Fully Working** | Admin-only for create/update; officer can ack/resolve/dismiss |
| 32 | **PDF Report Generation** | `reports.py:54-127`, `dashboard/intelligence_report.py` | ❌ Not in API | ❌ CSV only in API; PDF only in Streamlit | **Missing** | API gap; documented limitation |

---

## Workflow Verification

### WORKFLOW A: User Registration → Login → Complaint → Assignment → Resolution
| Step | Status | Notes |
|------|--------|-------|
| Register user (admin) | ✅ | `POST /admin/users` |
| Login as officer | ✅ | `POST /auth/login`; tokens returned |
| Submit public complaint | ✅ | `POST /public/complaints`; ref number returned |
| Track complaint by ref | ✅ | `GET /public/complaints/{ref}` |
| Officer assigns case | ✅ | `POST /cases/` with officer token; `auto_assign: true` |
| Status change by officer | ✅ | `POST /cases/{id}/status` |
| Resolution | ✅ | Status transitions functional |

### WORKFLOW B: Evidence Upload → Hash → Verification → CoC → Report
| Step | Status | Notes |
|------|--------|-------|
| Upload evidence (multipart) | ✅ | `POST /complaints/{ref}/evidence`; `case_id` form field |
| Download evidence | ✅ | `api_client.download(path, filename)` |
| Verify integrity (audit chain) | ✅ | `GET /audit/verify`; block_hash chain |
| Chain of Custody | ❌ | No dedicated API endpoint; use audit logs |
| Generate CSV report | ✅ | `POST /reports/`; `report_type`, `days` |

### WORKFLOW C: Threat Feed → IOC Enrichment → Correlation → Dashboard
| Step | Status | Notes |
|------|--------|-------|
| Load threat feed | ✅ | `GET /threat-monitoring/feed` |
| Enrich IOC | ❌ | Returns simulated verdicts; not real VT/SH |
| Correlate events+IOCs | ✅ | `GET /intel/events/correlate?value=` |
| Display on dashboard | ✅ | ThreatIntel page shows feed + events |

### WORKFLOW D: Admin Login → User Management → Role Assignment → Audit
| Step | Status | Notes |
|------|--------|-------|
| Admin login | ✅ | `POST /auth/login`; `mfa_required` may trigger |
| List users | ✅ | `GET /admin/users` |
| Create user | ✅ | `POST /admin/users` |
| Toggle active/inactive | ✅ | `PUT /admin/users/{id}` with `{is_active}` |
| Audit log entries | ✅ | `GET /audit/`; chain hash verified |

---
*End of Feature Status Matrix*