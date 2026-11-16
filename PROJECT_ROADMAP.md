# CyberIntelX — Project Roadmap

**Current Phase**: Phase 7 — Security and Production Readiness (pending)  
**Roadmap Version**: v1.0 — created Mon Nov 16 2026  
**Target Completion**: Phase 12 documentation + production deployment

---

## Near-Term Roadmap (Next 30 Days)

| Week | Focus | Deliverables | Success Criteria |
|------|-------|-------------|------------------|
| **Week 1** | Security Hardening | - Rotate `SECRET_KEY`; tighten CORS from `["*"]`; add `RATE_LIMIT_STORAGE=redis://...`; run `pip-audit` + `npm audit`; add CSP header middleware | No hardcoded secrets in code; CORS origins specific; rate limit storage configured; no high-severity dependency vulnerabilities |
| **Week 2** | MFA Completion | - Add TOTP secret generation UI + QR code to `Login.tsx`; implement `MfaEnrollRequest`/`MfaVerifyRequest` flows in backend; test end-to-end MFA challenge | React login shows TOTP input when `mfa_required`; backend `MfaEnrollRequest`/`MfaVerifyRequest` endpoints functional; 2FA flow works end-to-end |
| **Week 3** | API Gaps & RBAC | - Add chain-of-custody API endpoints (`GET/POST /cases/{id}/custody`); verify RBAC matrix covers all 84 endpoints; document which roles can access which routes; add RBAC integration test | All 84 endpoints have appropriate `@router.*(Depends(require_*_role))` or `require_permission`; RBAC matrix documented; officer/investigator/analyst role access verified |
| **Week 4** | Production Readiness | - Create Dockerfiles (backend + frontend); write `docker-compose.yml`; write `.env.production.example`; verify health checks `/health`/`/metrics`; run deployment checklist from `DEPLOYMENT_GUIDE.md` | Docker images build; compose up runs; health checks pass; deployment checklist 100% complete; pilot deploy to Vercel+Render |

---

## Mid-Term Roadmap (Next 60–90 Days)

| Week | Focus | Deliverables | Success Criteria |
|------|-------|-------------|------------------|
| **Week 5–6** | PDF Report Generation | - Add `POST /reports/` PDF support or document as known CSV-only gap; add `Report` format enum (`csv`, `pdf`); if PDF, add `weasyprint` or `reportlab` dependency | CSV still functional; PDF endpoint added if required; dependency added without breaking tests |
| **Week 7–8** | Background Workers | - Document Celery/APScheduler requirement for scheduled collectors; add `beat` config note; optionally integrate minimal APScheduler for non-blocking RSS/NVD collection | Collectors no longer block API (or documented limitation); APScheduler configured for future scheduled runs; `feedparser` collector runs in `asyncio.to_thread` |
| **Week 9–10** | IOC Enrichment API | - Replace `_simulate_provider` stub with real VirusTotal/Shodan API integration (requires API keys); add env vars `VIRUSTOTAL_API_KEY`, `SHODAN_API_KEY`; update docs | IOC enrichment returns real threat intel (if keys configured); otherwise clearly labeled as simulated; API keys optional, not blocked |
| **Week 11–12** | Advanced Features | - Add campaign monitoring API endpoints; fraud pattern detection scoring; risk scoring integration into investigation workflow; threat actor intelligence enrichment | New API endpoints functional; scoring wired into case/complaint workflow; dashboards show additional metrics |

---

## Long-Term Roadmap (Next 180 Days)

| Milestone | Target | Description |
|-----------|--------|-------------|
| **Production Deployment** | Q1 2027 | Deploy to Vercel + Render with PostgreSQL; HTTPS; custom domains; all P0/P1 defects resolved; CI/CD pipeline operational |
| **Multi-Tenant Support** | Q2 2027 | Add organization/tenant isolation; separate DB schemas or tenant_id column; RBAC per-tenant; migration from single-tenant to multi-tenant |
| **Advanced Analytics** | Q3 2027 | Real-time threat analytics; dashboards with d3.js/plotly integration; predictive risk scoring; export to BI tools (Superset, Metabase) |
| **Mobile Responsiveness Enhancement** | Q3 2027 | Full mobile-first redesign; touch-friendly controls; PWA features (offline cache, push notifications) |
| **Third-Party Integrations** | Q4 2027 | CISA feed API; Palo Alto PanOS integration; MITRE ATT&CK mapping; open-case collaboration tools |
| **Code Quality & Linting** | Q4 2027 | Add `ruff`, `black`, `isort`; set up pre-commit hooks; achieve 100% type coverage on new code; CI gate with `pip-audit` and `npm audit` |

---

## Phase Gate Checkpoints

| Gate | Criteria | Owner | Date |
|------|----------|-------|------|
| **Gate A: Security Hardened** | No hardcoded secrets; CORS tightened; `SECRET_KEY` rotated; `pip-audit` clean; CSP header present | Security Lead | Week 1 |
| **Gate B: MFA Complete** | TOTP UI in login; backend enroll/verify flows; end-to-end test passing | Frontend Lead | Week 2 |
| **Gate C: API Complete** | All 84 endpoints have permission wiring; chain-of-custody API; RBAC matrix documented | Backend Lead | Week 3 |
| **Gate D: Production Ready** | Dockerfiles + compose; health checks pass; deployment checklist 100%; pilot deployed | DevOps Lead | Week 4 |
| **Gate E: Feature Complete** | PDF reports (or documented gap); background workers documented; IOC enrichment real or clearly labeled; advanced features started | Product Lead | Weeks 5–12 |
| **Gate F: Production Launch** | All gates passed; stakeholder sign-off; monitoring operational; backup strategy confirmed | Project Manager | Q1 2027 |

---

## Success Metrics (Target Values)

| Metric | Current | Target | Delta |
|--------|---------|--------|-------|
| Functions verified working | 237 | 665 (100%) | +428 |
| Features fully working | 20 | 32 (100%) | +12 |
| API endpoints with permission wiring | 22/84 (26%) | 84/84 (100%) | +62 |
| Test pass rate (SQLite) | 237/237 (100%) | 237/237 (100%) | — |
| Deployment artifacts | 0/5 (0%) | 5/5 (100%) | +5 |
| Streamlit pages migrated | 19/68+ (28%) | 68/68+ (100%) | +49+ |
| MFA flow functional | ❌ (partial) | ✅ (complete) | +1 |
| CORS origins specific | ❌ (`["*"]`) | ✅ (specific domains) | +1 |
| Rate limit storage persistent | ❌ (in-memory) | ✅ (Redis) | +1 |

---

## Risks and Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| External API keys (VT, SH, CISA) not available in production | Medium | High | Design enrichment as optional; clearly label simulated; API keys via env vars only; no hardcoded keys |
| RBAC permission gaps discovered post-launch | Medium | Medium | Gate C (RBAC matrix) before launch; document all role→permission mappings; test each role→route combination |
| Docker/production config drift | Medium | Medium | CI/CD pipeline validates Docker build; `docker-compose.yml` checked on every merge; deployment guide followed strictly |
| Test suite times out again | High | Medium | Run subsets; use `monkeypatch` + `cache_clear` + `limiter.reset` for rate-limit tests; document manual test steps |
| Streamlit legacy pages accumulate technical debt | Medium | Low | Isolate until migration; `MIGRATION_MODE` toggle; only delete after Gate D confirmed |
| CORS misconfiguration in production | Low | High | Gate A enforces specific origins; pre-deploy script validates `CORS_ORIGINS` not `["*"]` |
| No background worker infrastructure | Medium | Medium | Document limitation; future APScheduler/Celery; collectors run inline with `asyncio.to_thread` |

---
*End of Project Roadmap*