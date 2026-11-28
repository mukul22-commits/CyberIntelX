# CyberIntelX Production Security Remediation

## Overview

This document addresses known security weaknesses identified during the production audit. Each finding includes: **CURRENT STATE**, **RISK**, **REMEDIATION**, **VERIFICATION**, and **PRIORITY**.

---

## 1. SECRET_KEY Management

### CURRENT STATE
- `SECRET_KEY` stored in `.env` with dev value: `dev-secret-key-change-in-production-2026`
- Backend `config.py` validator requires `SECRET_KEY` (fail-closed) but accepts any non-empty string
- No validation of key entropy or rotation policy

### RISK
- **CRITICAL**: Predictable/weak secret enables JWT forgery, session hijacking, token tampering
- Dev key in version control history (`.env` should be gitignored but may have been committed)

### REMEDIATION
1. **Generate production key**: `openssl rand -base64 64` (512-bit)
2. **Add entropy validation** in `backend/app/core/config.py`:
   ```python
   @model_validator(mode="after")
   def _validate_secret_key(self):
       if self.is_production:
           if len(self.SECRET_KEY) < 64:
               raise ValueError("SECRET_KEY must be at least 64 characters in production")
           # Check not default/dev value
           if "dev" in self.SECRET_KEY.lower() or "change" in self.SECRET_KEY.lower():
               raise ValueError("SECRET_KEY appears to be a development value")
       return self
   ```
3. **Document rotation procedure**: Quarterly rotation, update `token_version` for all users to invalidate existing tokens
4. **Use secret manager** in production (AWS Secrets Manager, HashiCorp Vault, Azure Key Vault)

### VERIFICATION
- [ ] `SECRET_KEY` not in `.env.example` or any committed file
- [ ] Production deployment fails if key < 64 chars or contains "dev"
- [ ] Rotation procedure documented and tested

### PRIORITY: P0

---

## 2. ADMIN_PASSWORD Management

### CURRENT STATE
- `ADMIN_PASSWORD` in `.env` with dev value
- Backend seeds admin on startup if `ADMIN_PASSWORD` set
- Validator requires `ADMIN_PASSWORD` in production

### RISK
- **CRITICAL**: Default admin credentials known if `.env` exposed
- No password complexity enforcement for admin seed (uses same 12-char minimum)

### REMEDIATION
1. **Remove default from `.env.example`** — only document variable name
2. **Enforce stronger admin password**: 16+ chars, require symbol/number/upper/lower
3. **Force password change on first login** — add `must_change_password` flag to `Credential` model
4. **Generate random admin password** on first deploy, output to secure channel only

### VERIFICATION
- [ ] `ADMIN_PASSWORD` not in any committed file
- [ ] Admin user created with `must_change_password=true`
- [ ] First login forces password change

### PRIORITY: P0

---

## 3. DB_SSL Configuration

### CURRENT STATE
- `DB_SSL` accepts: `disable`, `prefer`, `require`
- Default: `prefer`
- Production validator requires `require`
- Local development uses `disable`

### RISK
- **HIGH**: `prefer` allows downgrade to unencrypted connections
- Credentials and data transmitted in cleartext if MITM

### REMEDIATION
1. **Change default to `require`** in `config.py`
2. **Local dev override**: `DB_SSL=disable` only via explicit `.env.local` (gitignored)
3. **Add connection verification** on startup:
   ```python
   async def verify_ssl_connection(engine):
       async with engine.connect() as conn:
           result = await conn.execute(text("SHOW ssl"))
           ssl_status = result.scalar()
           if settings.is_production and ssl_status != "on":
               raise RuntimeError("PostgreSQL SSL not enabled in production")
   ```

### VERIFICATION
- [ ] Production deployment fails if `DB_SSL != require`
- [ ] Connection test verifies SSL active
- [ ] Local dev works with explicit override

### PRIORITY: P0

---

## 4. Email Validation

### CURRENT STATE
- Backend uses `str` for email fields instead of `EmailStr` (pydantic[email])
- Reason: `EmailStr` rejects `.local` domains used in development
- `Contact_email` in complaints, `User.email` — both use `String(255)` with manual validation

### RISK
- **MEDIUM**: Invalid email formats accepted, breaks notifications, enables typosquatting

### REMEDIATION
1. **Create custom `ValidEmail` type** in `backend/app/db/types.py`:
   ```python
   from pydantic import EmailStr
   from pydantic_core import core_schema
   
   class ValidEmail(str):
       @classmethod
       def __get_pydantic_json_schema__(cls, core_schema, handler):
           return handler(core_schema.str_schema(format="email"))
       
       @classmethod
       def __get_pydantic_core_schema__(cls, source, handler):
           def validate(v: str) -> str:
               # Allow .local for dev
               if settings and settings.ENV == "development" and v.endswith(".local"):
                   return v
               # Otherwise strict RFC 5322
               return EmailStr._validate(v)
           return core_schema.with_info_plain_validator_function(validate)
   ```
2. **Apply to all email fields**: `User.email`, `Complaint.contact_email`, `ComplaintCreateRequest.contact_email`
3. **Add frontend validation** matching backend rules

### VERIFICATION
- [ ] Invalid emails rejected in production
- [ ] `.local` emails accepted in development only
- [ ] Frontend shows same validation errors

### PRIORITY: P1

---

## 5. Content Security Policy (CSP)

### CURRENT STATE
- `SecurityHeadersMiddleware` sets CSP with `'unsafe-inline'` for scripts and styles
- No nonce-based CSP
- `script-src 'self' 'unsafe-inline'` and `style-src 'self' 'unsafe-inline'`

### RISK
- **HIGH**: XSS via injected inline scripts/styles
- `'unsafe-inline'` defeats primary CSP protection

### REMEDIATION
1. **Generate per-request nonce** in middleware:
   ```python
   import secrets
   nonce = secrets.token_urlsafe(16)
   request.state.csp_nonce = nonce
   ```
2. **Update CSP header** to use nonce:
   ```python
   csp = f"default-src 'self'; script-src 'self' 'nonce-{nonce}'; style-src 'self' 'nonce-{nonce}'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
   ```
3. **Pass nonce to templates/frontend**:
   - Dashboard: Inject nonce into Streamlit HTML (limited control)
   - React: Use `nonce` attribute on `<script>` and `<style>` tags via Vite plugin
4. **Remove `'unsafe-inline'`** once nonce working

### VERIFICATION
- [ ] CSP header contains nonce, no `'unsafe-inline'`
- [ ] Frontend loads with nonce attributes
- [ ] No CSP violations in browser console
- [ ] Dashboard pages render correctly

### PRIORITY: P1

---

## 6. Automated Dependency Scanning

### CURRENT STATE
- CI workflow (`.github/workflows/ci.yml`) includes:
  - `pip-audit -r backend/requirements.txt --fail-on=high`
  - `npm audit --audit-level=high`
- Not verified as executing successfully
- No scheduled scans
- No SARIF upload to GitHub Security tab

### RISK
- **MEDIUM**: Vulnerable dependencies undetected between manual runs
- No visibility in GitHub Security Advisories

### REMEDIATION
1. **Verify CI runs**: Trigger workflow, confirm both audits pass
2. **Add scheduled runs**: Weekly cron in CI
3. **Upload SARIF**: Use `github/codeql-action/upload-sarif` for pip-audit and npm audit
4. **Add dependabot alerts**: Enable in GitHub repo settings
5. **Pin all dependencies**: Both `requirements.txt` files already fully pinned (`==`)

### VERIFICATION
- [ ] CI workflow shows passing pip-audit and npm audit
- [ ] SARIF results appear in GitHub Security tab
- [ ] Dependabot configured and active

### PRIORITY: P1

---

## 7. Secrets Detection in CI

### CURRENT STATE
- No secrets scanning in CI
- `.env` in `.gitignore` but historical commits may contain secrets
- No pre-commit hooks for secrets detection

### RISK
- **HIGH**: Accidental commit of API keys, passwords, tokens
- Historical secrets in git history

### REMEDIATION
1. **Add trufflehog or gitleaks to CI**:
   ```yaml
   - name: Secrets scan
     uses: trufflesecurity/trufflehog@main
     with:
       path: ./
       base: main
       head: HEAD
   ```
2. **Add pre-commit hook** for developers:
   ```yaml
   # .pre-commit-config.yaml
   - repo: https://github.com/trufflesecurity/trufflehog
     rev: v3.88.0
     hooks:
       - id: trufflehog
   ```
3. **Scan git history**: `trufflehog git file://. --since-commit <initial>`

### VERIFICATION
- [ ] CI fails on detected secrets
- [ ] Pre-commit hook catches secrets before commit
- [ ] Historical scan clean or remediated

### PRIORITY: P1

---

## 8. Dashboard XSS via `unsafe_allow_html`

### CURRENT STATE
- `dashboard/login.py` uses `unsafe_allow_html=True` for login card styling
- Multiple dashboard pages use `unsafe_allow_html` for custom HTML/CSS
- User-controlled data not sanitized before HTML injection

### RISK
- **HIGH**: Stored/reflected XSS if any user input reaches `unsafe_allow_html` output
- Streamlit's `st.markdown(unsafe_allow_html=True)` executes arbitrary HTML/JS

### REMEDIATION
1. **Audit all `unsafe_allow_html=True` usages** in dashboard:
   ```bash
   Select-String -Pattern "unsafe_allow_html" -Path dashboard\*.py
   ```
2. **Replace with safe Streamlit components**:
   - Use `st.html()` (Streamlit 1.31+) with sanitized HTML
   - Use native `st.markdown()` without HTML
   - Move styling to `dashboard/cyber_theme.py` CSS injection
3. **If HTML required**: Sanitize with `bleach` or `nh3` before rendering

### VERIFICATION
- [ ] No `unsafe_allow_html=True` in production dashboard code
- [ ] All styling via `cyber_theme.py` or Streamlit native components
- [ ] XSS payloads in inputs rendered as text, not executed

### PRIORITY: P1

---

## 9. Rate Limiting Coverage

### CURRENT STATE
- Backend: SlowAPI with per-role limits (AUTH=5/min, PUBLIC=10/min, OFFICER=120/min, ADMIN=60/min)
- In-memory storage by default (`RATE_LIMIT_STORAGE=""`)
- Dashboard: No rate limiting on legacy pages
- React: Relies on backend rate limits

### RISK
- **MEDIUM**: In-memory limits don't work across multiple workers
- Dashboard legacy pages unprotected
- No distributed rate limiting for production scaling

### REMEDIATION
1. **Configure Redis storage** for production:
   ```bash
   RATE_LIMIT_STORAGE=redis://localhost:6379/1
   ```
2. **Add rate limiting to Dashboard API client** (if dashboard makes direct API calls)
3. **Document limits** in API docs
4. **Test distributed rate limiting** with multiple backend workers

### VERIFICATION
- [ ] Rate limits enforced across multiple backend workers
- [ ] 429 responses include `Retry-After` header
- [ ] Dashboard legacy pages migrated to API (inherit backend limits)

### PRIORITY: P2

---

## 10. File Upload Security

### CURRENT STATE
- Backend: Magic-byte validation (always-on), extension allowlist, ClamAV (fail-open), path traversal protection, 50MB limit
- Dashboard: Legacy uploads write directly to filesystem (`evidence/` folder)
- React: No upload UI yet

### RISK
- **MEDIUM**: Dashboard legacy bypasses backend security controls
- ClamAV fail-open means infected files may be stored if AV down
- No file type verification on dashboard legacy uploads

### REMEDIATION
1. **Migrate all dashboard uploads to API** (use `api_client.py` upload methods)
2. **Make ClamAV fail-closed option** for high-security deployments:
   ```python
   AV_FAIL_OPEN = False  # configurable
   ```
3. **Add file quarantine** on AV detection — move to isolated storage, alert admin
4. **Implement upload scanning queue** for async AV processing

### VERIFICATION
- [ ] All uploads go through backend API
- [ ] Malicious file test (EICAR) blocked or quarantined
- [ ] Path traversal attempts blocked
- [ ] File size limits enforced

### PRIORITY: P1

---

## 11. Audit Log Integrity

### CURRENT STATE
- Backend: Tamper-evident chain with block hashes (`audit_logs.block_hash`)
- Chain verification endpoint: `/audit/verify`
- Dashboard: Legacy `audit.db` separate, not integrated

### RISK
- **LOW**: Backend audit chain cryptographically sound
- Dashboard legacy audit not migrated

### REMEDIATION
1. **Migrate dashboard audit to backend** — already in progress via `legacy_migration_ledger`
2. **Add scheduled chain verification** job (daily)
3. **Alert on verification failure** — security event + notification

### VERIFICATION
- [ ] `/audit/verify` returns valid chain
- [ ] Scheduled verification job runs and alerts on failure
- [ ] Legacy audit data imported with chain continuity

### PRIORITY: P2

---

## 12. CORS Configuration

### CURRENT STATE
- `CORS_ORIGINS = ["http://localhost:3000", "http://localhost:8080"]` in config
- Production must override via environment
- Allows credentials (`allow_credentials=True`)

### RISK
- **MEDIUM**: Overly permissive CORS in production enables credentialed requests from attacker domains

### REMEDIATION
1. **Production CORS must be explicit**: No wildcards, exact origins only
2. **Validate in config**:
   ```python
   @model_validator(mode="after")
   def _validate_cors(self):
       if self.is_production:
           for origin in self.CORS_ORIGINS:
               if origin == "*" or "localhost" in origin:
                   raise ValueError("Production CORS_ORIGINS must not contain wildcards or localhost")
       return self
   ```
3. **Document required production origins** (React app domain, dashboard domain if separate)

### VERIFICATION
- [ ] Production deployment fails with localhost in CORS
- [ ] CORS headers match configured origins exactly

### PRIORITY: P1

---

## 13. Security Headers Completeness

### CURRENT STATE
- `SecurityHeadersMiddleware` sets: CSP, X-Frame-Options, Referrer-Policy, X-Content-Type-Options
- Missing: `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy`

### RISK
- **LOW**: Missing headers reduce defense-in-depth

### REMEDIATION
Add to `SecurityHeadersMiddleware`:
```python
headers = {
    "Content-Security-Policy": csp,
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Content-Type-Options": "nosniff",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
}
```

### VERIFICATION
- [ ] All headers present in responses
- [ ] SecurityHeaders test passes (already exists)

### PRIORITY: P2

---

## 14. Session/Token Security

### CURRENT STATE
- JWT: 60min access, 7d refresh, token versioning
- Refresh token rotation on use, reuse detection
- MFA: TOTP with counter tracking
- Lockout: Exponential backoff

### GAPS
- No absolute session timeout (refresh token valid 7 days regardless of activity)
- No concurrent session limit
- No device/session management UI

### REMEDIATION
1. **Add absolute session timeout**: `MAX_SESSION_DAYS = 30`, invalidate refresh tokens older than this
2. **Add concurrent session limit**: Configurable (e.g., 5), revoke oldest on exceed
3. **Add session management API**: `GET /auth/sessions`, `DELETE /auth/sessions/{id}`
4. **React UI**: Active sessions page with revoke button

### VERIFICATION
- [ ] Refresh tokens older than 30 days rejected
- [ ] Concurrent session limit enforced
- [ ] Session management UI functional

### PRIORITY: P2

---

## 15. Password Policy

### CURRENT STATE
- Minimum 12 characters (enforced in `AuthService.create_user` and `reset_password`)
- bcrypt hashing (cost factor default 12)
- No complexity requirements (upper, lower, digit, symbol)
- No breach checking (HaveIBeenPwned)

### RISK
- **MEDIUM**: Weak passwords allowed (e.g., "passwordpassword123")

### REMEDIATION
1. **Add complexity requirement**:
   ```python
   def validate_password_strength(password: str) -> list[str]:
       errors = []
       if not re.search(r"[A-Z]", password): errors.append("uppercase letter")
       if not re.search(r"[a-z]", password): errors.append("lowercase letter")
       if not re.search(r"\d", password): errors.append("digit")
       if not re.search(r"[!@#$%^&*]", password): errors.append("special character")
       return errors
   ```
2. **Optional: Integrate HaveIBeenPwned API** (k-anonymity model)
3. **Apply to**: User creation, password reset, admin reset

### VERIFICATION
- [ ] Weak passwords rejected with specific feedback
- [ ] Frontend shows password strength meter
- [ ] No regression in auth tests

### PRIORITY: P2

---

## 16. Production Deployment Checklist

### INFRASTRUCTURE
- [ ] Managed PostgreSQL (RDS/Cloud SQL) with encryption at rest, backup, PITR
- [ ] Redis for rate limiting, caching, sessions (managed, TLS)
- [ ] TLS termination at load balancer (ALB/Cloudflare/Traefik)
- [ ] WAF rules for common attacks (SQLi, XSS, path traversal)
- [ ] Network segmentation: public LB → private backend → private DB

### APPLICATION
- [ ] `ENV=production` set
- [ ] `DB_SSL=require`
- [ ] `SECRET_KEY` ≥64 chars, high entropy, from secret manager
- [ ] `ADMIN_PASSWORD` ≥16 chars, from secret manager, rotated after first login
- [ ] `CORS_ORIGINS` exact production domains only
- [ ] `RATE_LIMIT_STORAGE=redis://...`
- [ ] `AV_ENABLED=true` with ClamAV cluster
- [ ] Log aggregation (CloudWatch, Datadog, Loki)
- [ ] Metrics export (Prometheus/Grafana)
- [ ] Health checks: `/health`, `/metrics`, DB connectivity

### OPERATIONS
- [ ] Backup/restore runbook tested
- [ ] Incident response plan
- [ ] Secret rotation schedule documented
- [ ] Dependency update process (monthly)
- [ ] Security scan schedule (weekly CI, monthly manual)

---

## Remediation Priority Summary

| Priority | Findings | Count |
|----------|----------|-------|
| P0 | SECRET_KEY, ADMIN_PASSWORD, DB_SSL | 3 |
| P1 | Email Validation, CSP, Dependency Scanning, Secrets Detection, Dashboard XSS, File Upload, CORS | 7 |
| P2 | Rate Limiting, Audit Log Integrity, Security Headers, Session/Token, Password Policy | 5 |

**Total: 15 security findings**

---

## Implementation Order

1. **Week 1**: P0 findings (secrets, DB_SSL, admin password) — block production deploy
2. **Week 2**: P1 findings — CSP, email validation, dependency scanning, secrets detection, dashboard XSS, file upload migration, CORS
3. **Week 3**: P2 findings — rate limiting Redis, audit verification, security headers, session limits, password policy
4. **Week 4**: Production deployment prep — infrastructure, runbooks, verification

---

## Verification Commands

```powershell
# Verify no secrets in committed files
Select-String -Pattern "SECRET_KEY|ADMIN_PASSWORD|VT_API_KEY" -Path .env, .env.example, docker-compose.yml 2>$null

# Check CSP header
curl -I http://localhost:8000/health | Select-String "Content-Security-Policy"

# Verify SSL connection
psql "postgresql://...?sslmode=require" -c "SHOW ssl"

# Run dependency audits
cd backend; pip-audit -r requirements.txt --fail-on=high
cd frontend; npm audit --audit-level=high

# Test rate limiting
for i in {1..10}; do curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8000/api/v1/auth/login -X POST -d '{}'; done
```