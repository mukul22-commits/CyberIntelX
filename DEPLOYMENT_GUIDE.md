# CyberIntelX — Deployment Guide

**Purpose**: Step-by-step instructions to deploy CyberIntelX in production without Streamlit.  
**Target Architecture**: React (Vite) + FastAPI (Python) + PostgreSQL 17  
**Estimated Time**: 30–45 minutes (once infrastructure is ready)  
**Prerequisites**: PostgreSQL 17 access, domain/HTTPS, code repository, production secrets.

---

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Step 1: Set Up PostgreSQL](#step-1-set-up-postgresql)
3. [Step 2: Configure Environment Variables](#step-2-configure-environment-variables)
4. [Step 3: Run Database Migrations](#step-3-run-database-migrations)
5. [Step 4: Start the Backend API](#step-4-start-the-backend-api)
6. [Step 5: Build and Deploy the Frontend](#step-5-build-and-deploy-the-frontend)
7. [Step 6: Configure HTTPS and Custom Domains](#step-6-configure-https-and-custom-domains)
8. [Step 7: Verify the Deployment](#step-7-verify-the-deployment)
9. [Step 8: Post-Deployment Checklist](#step-8-post-deployment-checklist)
10. [Troubleshooting](#troubleshooting)
11. [Rollback Procedure](#rollback-procedure)

---

## 1. Prerequisites

| Item | Minimum Requirement |
|------|---------------------|
| PostgreSQL 17 | Access to a running instance (managed: Render, Railway, Supabase; or self-hosted) |
| Python 3.11+ | Local environment or Docker |
| Node.js 20+ | Local environment or Docker |
| Git | Repository access |
| Domain (optional) | For custom HTTPS (e.g., `cix.your-domain.com`) |
| Ports open | 80 (HTTP), 443 (HTTPS), 5432 (Postgres, if self-hosted) |

---

## 2. Step 1: Set Up PostgreSQL

### 2.1 If Using Render (Managed)

1. Sign up at [render.com](https://render.com) if needed.
2. New → PostgreSQL → select free or starter plan.
3. Render auto-creates a database with:
   - Connection string: `postgresql://postgres:PASSWORD@db.cix-xxx.up.railway.internal:5432/cyberintelx`
   - Role: `postgres` (superuser)
4. Create an app-tier role for the application:
   ```sql
   CREATE ROLE cix_app WITH LOGIN PASSWORD 'StrongPassword123!' NOINHERIT;
   GRANT ALL ON SCHEMA public TO cix_app;
   ```
5. Create a read-only role for analytics:
   ```sql
   CREATE ROLE cix_readonly NOINHERIT;
   GRANT SELECT ON ALL TABLES IN SCHEMA public TO cix_readonly;
   ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT TO cix_readonly;
   ```

### 2.2 If Self-Hosted (EC2/DO/VPS)

1. Install PostgreSQL 17: `sudo apt-postgresql-install-17` (or equivalent).
2. Create the database and user:
   ```bash
   sudo -u postgres createuser -SDR cix_app
   sudo -u postgres createdb -O cix_app cyberintelx
   ```
3. Set password:
   ```bash
   sudo -u postgres psql -c "ALTER ROLE cix_app WITH PASSWORD 'StrongPassword123!';"
   ```
4. Enable UUID/OPS extension if not already:
   ```bash
   sudo -u postgres psql -c "CREATE EXTENSION IF NOT EXISTS pgcrypto;"
   ```

### 2.3 Verify PostgreSQL

```bash
psql "postgresql://cix_app:StrongPassword123!@localhost:5432/cyberintelx"
\dt  -- list tables
```
Should show 31+ tables after migrations.

---

## 3. Step 2: Configure Environment Variables

Create a `.env.production` file (never commit this to git):

```bash
cd C:\Users\Mukul\CyberIntelX

# Edit with your favorite editor
notepad .env.production
```

**.env.production contents**:

```
# ============================================================
# CyberIntelX Production Environment
# ============================================================

# Database
POSTGRES_URL=postgresql://cix_app:StrongPassword123!@db.example.com:5432/cyberintelx

# Security
SECRET_KEY=nhR8mQ2sL9pW4jK7oP6rT1uV3wX5yZ8aB  # 32+ chars, random
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=60

# Migration
MIGRATION_MODE=false  # <— Critical: disables SQLite legacy path

# Frontend API base (React)
VITE_API_BASE_URL=https://cix-api.render.com/api/v1

# Rate limiting (optional — Redis for persistence)
# RATE_LIMIT_STORAGE=redis://:redis-password@redis.example.com:6379/0

# CORS (tighten from ["*"] for production)
CORS_ORIGINS=https://cix-app.vercel.app
```

**Important**: 
- `MIGRATION_MODE=false` is critical — without it, the app may default to legacy SQLite mode depending on how the env is loaded.
- `SECRET_KEY` must be strong and random; never use the dev `dev-secret-key-change-in-production-2026`.
- `CORS_ORIGINS` should match your Vercel/Render frontend domain.

---

## 4. Step 3: Run Database Migrations

### 4.1 Using Alembic Directly

```bash
# Install deps if not already
pip install alembic

# Set the env var so Alembic reads .env.production
export PYTHONPATH=/path/to/CyberIntelX/backend:$PYTHONPATH

# Run migrations to head
cd backend
alembic upgrade head
```

### 4.2 Using the App Startup (automatic)

The FastAPI app calls `seed_defaults()` at startup with `try/except`, so migrations are applied on first run if using the production configuration.

### 4.3 Verify Migrations Applied

```bash
cd backend
alembic heads  -- shows latest migration revision
alembic history  -- shows applied migrations count
```
Should show 15 (or 17 including 016+017) migrations in the chain.

### 4.4 Seed Defaults (optional — populates RBAC + admin user)

The app will attempt to seed defaults on startup if `seed_defaults()` is called in `main.py`. This creates:
- Admin user (if not exists)
- RBAC DEFAULT_ROLES matrix
- Officer/investigator/analyst/supervisor/admin roles

```python
# In backend/app/main.py startup:
try:
    from backend.app.core.rbac import seed_defaults
    seed_defaults()  # creates admin, RBAC matrix, etc.
except Exception as e:
    logger.warning(f"seed_defaults failed (non-fatal): {e}")
```

---

## 5. Step 4: Start the Backend API

### 5.1 Local Development (without Docker)

```bash
# From repo root
cd C:\Users\Mukul\CyberIntelX

# Activate venv (or create one)
python -m venv .venv-cix-prod
.\.venv-cix-prod\Scripts\activate

# Install deps
pip install -r backend/requirements.txt  # includes feedparser==6.0.12

# Start uvicorn with production env
cd backend
export PYTHONPATH=.:$PYTHONPATH
uvicorn app.main:app --host 0.0.0.0 --port 8000 --env-file .env.production
```

### 5.2 With Docker (recommended)

```bash
# Build
docker build -t cix-backend -f backend/Dockerfile ./backend

# Run
docker run -d \
  -p 8000:8000 \
  -e POSTGRES_URL=postgresql://cix_app:StrongPassword123!@host:5432/cyberintelx \
  -e SECRET_KEY=nhR8mQ2sL9pW4jK7oP6rT1uV3wX5yZ8aB \
  -e MIGRATION_MODE=false \
  -e VITE_API_BASE_URL=https://cix-api.render.com/api/v1 \
  --name cix-backend \
  cix-backend
```

### 5.3 Verify Backend is Running

```bash
curl -s http://localhost:8000/health
# Expected: {"status":"ok"} or similar JSON

curl -s http://localhost:8000/metrics
# Expected: Prometheus metrics text

curl -s http://localhost:8000/auth/login -X POST -H "Content-Type: application/json" -d '{"email":"admin@test.local","password":"adminpass"}'
# Expected: JSON with access_token, refresh_token, user object
```

---

## 6. Step 5: Build and Deploy the Frontend

### 6.1 Local Build

```bash
cd C:\Users\Mukul\CyberIntelX

# Install deps (once)
npm ci  # or: npm install

# Build for production
npm run build
# Output: frontend/dist/ with static assets (~234 kB, 30 modules)
```

### 6.2 Deploy to Vercel

#### Option A: Vercel CLI

```bash
# Install Vercel CLI
npm i -g vercel

# Login
vercel login

# Deploy
vercel --prod --env VITE_API_BASE_URL=https://cix-api.render.com/api/v1
```

#### Option B: GitHub Integration

1. Push frontend code to a GitHub repository.
2. Import the repo in Vercel dashboard.
3. Set environment variable `VITE_API_BASE_URL` in Vercel project settings.
4. Deploy automatically on each push.

#### Option C: Render (alternative to Vercel)

1. New → Static Site on Render.
2. Connect GitHub repository.
3. Build command: `npm run build`.
4. Publish directory: `dist`.
5. Set environment variable `VITE_API_BASE_URL` to backend URL.
6. Deploy.

### 6.3 Verify Frontend

After deployment, visit the Vercel/Render URL:
- Login page should appear.
- Log in with admin credentials (or create via API).
- Navigate through pages: Dashboard, Cases, Complaints, Threat Intel, IOCs, Alerts, Admin, Audit, Reports.
- KPI cards should render; the "New Complaints (today)" card should show today's count, not the first key.

---

## 7. Step 6: Configure HTTPS and Custom Domains

### 7.1 Vercel (automatic)

1. In Vercel dashboard → Domain → Add Domain.
2. Enter `cix.your-domain.com`.
3. Vercel will provide DNS records (CNAME, TXT) to add.
4. Vercel auto-provisionlets Encrypt SSL.
5. Wait ~2 minutes for propagation.

### 7.2 Render (manual or automatic)

1. In Render dashboard → Domain → Add Custom Domain.
2. Enter domain; Render provides DNS records.
3. Add TXT record for verification, then CNAME for the service.
4. HTTPS becomes available once DNS propagates.

### 7.3 Self-Hosted with Nginx (if not using managed provider)

1. Obtain TLS certificate: `sudo certbot --nginx -d cix.your-domain.com`
2. Configure Nginx as in the `DEPLOYMENT_ARCHITECTURE.md` nginx.conf.
3. Ensure port 80/443 are open on the server firewall.
4. Set up DNS A record pointing to server IP.

---

## 8. Step 7: Verify the Deployment

### 8.1 Basic Health Checks

```bash
# Backend health
curl -s http://your-backend-url/health | jq

# Backend metrics
curl -s http://your-backend-url/metrics | head -20

# API login (test)
curl -s -X POST http://your-backend-url/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@test.local","password":"adminpass"}' | jq

# Verify user object included
# Should see: "user": {"id":"...","email":"...","full_name":"...","role":"admin",...}
```

### 8.2 Frontend Functional Tests

| Test | Expected |
|------|----------|
| Login with admin role | Redirect to dashboard; `user.role === 'admin'` |
| Dashboard KPI cards render | Total complaints, open cases, IOCs tracked, MTTR, new complaints (today) |
| Cases list loads | Table with case numbers, titles, categories, priorities, status |
| Create new case | Success; appears in list; permission guard (`cases:create`) |
| Public complaint submission | Returns `reference_number`; trackable via `/public/track` |
| Threat intel tab switch | Events/feed/collectors tabs functional |
| IOC enrichment note shown | "Current enrichment is simulated (not live VT/SH)" |
| Admin users list | Table with name, email, role, active status |
| Audit log chain | Entries visible; integrity OK |
| Report CSV generation | Download CSV file; no Python error |

### 8.3 RBAC Verification

| Role | Can Access |
|------|-----------|
| `admin` | All pages + admin CRUD |
| `supervisor` | Dashboard, cases, complaints, threat intel, IOCs, alerts (view only) |
| `analyst` | Dashboard (KPIs guarded), cases (read only), complaints (public track), threat intel, IOCs (read) |
| `investigator` | Same as analyst + some assignment abilities |
| `officer` | Dashboard (KPIs guarded), cases (own + read), complaints (create/public track), IOCs, alerts (ack/resolve) |
| `system_auditor` | Dashboard, audit log, readonly views |

---

## 9. Step 8: Post-Deployment Checklist

| Item | Done? | Notes |
|------|-------|-------|
| `MIGRATION_MODE=false` set in production env | ☐ | Critical; prevents SQLite legacy path |
| PostgreSQL `cix_app` role with correct perms | ☐ | GRANT ALL ON SCHEMA public |
| `SECRET_KEY` rotated to production value | ☐ | Never use dev `dev-secret-key-change-in-production-2026` |
| CORS origins tightened from `["*"]` | ☐ | Set to `[https://your-frontend-domain]` |
| `RATE_LIMIT_STORAGE` configured (Redis optional) | ☐ | For production persistence; in-memory resets on restart |
| TLS/HTTPS validated on custom domain | ☐ | Cert auto-provisioned on Vercel/Render; certbot if self-hosted |
| `feedparser==6.0.12` in requirements | ✅ | Already added; RSS collector works |
| Backend health `/health` returns 200 | ☐ | |
| Frontend builds without errors | ✅ | `npm run build` passes (30 modules, ~234 kB JS) |
| 237 backend tests pass (SQLite) | ☐ | Run `python -m pytest backend/tests -q` |
| No hardcoded secrets in committed code | ✅ | `.env` gitignored; verify git status |
| MFA flow testable (TOTP code input UI present) | ☐ | Login.tsx has `mfa_token` handling |
| PDF report generation (if needed) | ☐ | CSV only in API; documented gap |
| Cross-origin API calls working (if frontend on different domain) | ☐ | CORS configured; credentials supported |
| Database backup strategy documented | ☐ | Daily pg_dump or provider automated |
| Smoke test: end-to-end workflow A-D | ☐ | Register → Login → Complaint → Assignment → Resolution |

---

## 10. Troubleshooting

| Symptom | Likely Cause | Fix |
|---------|-------------|-----|
| `MIGRATION_MODE` not taking effect | `.env` not loaded at import; `os.environ.setdefault` in conftest overrides | Export `MIGRATION_MODE=false` in shell before running; or ensure FastAPI reads from env before test conftest |
| 404 on `/api/v1/` routes | CORS blocking; base URL mismatch | Verify `VITE_API_BASE_URL` matches deployed backend URL; check CORS origins |
| Login returns 401 no tokens | Wrong credentials; `MIGRATION_MODE` still true (SQLite mode) | Set `MIGRATION_MODE=false`; verify PostgreSQL user exists |
| Dashboard KPI "today" shows wrong count | `daily_trend[first key]` bug (fixed in new Dashboard) | Redeploy frontent; new Dashboard uses `daily_trend[today]` |
| Evidence upload 422 | Using query param `case_id` instead of form field | Use multipart form with field name `case_id`; category must be uppercase enum |
| 403 on analytics KPIs for officer role | Analytics endpoints admin-only; Dashboard now guards | Expected; officer sees guidance text instead of KPIs |
| Refresh token 401 after login | Token rotation normal; need to use new refresh token | Use the `refresh_token` returned from login; old one is revoked |
| `pip-audit` fails on high vulns | Outdated dependency pinning | Update `backend/requirements.txt`; run `pip install -U <pkg>` |
| Frontend build fails | TypeScript error | Run `npm run build` locally first; check `console` for specific error |
| PostgreSQL connection refused | Firewall; wrong host in `POSTGRES_URL` | Check security group; use correct host (render.com internal host or EC2 IP) |
| `alembic upgrade head` fails | Missing `psycopg2`; wrong DB URL | `pip install psycopg2-binary`; verify `POSTGRES_URL` format |

---

## 11. Rollback Procedure

If deployment fails or causes critical issues:

### 11.1 Rollback Frontend

```bash
# Vercel: revert to previous deployment
vercel rollback

# Or: redeploy previous build
vercel deploy --prebuilt dist/
```

### 11.2 Rollback Backend

```bash
# Docker: restart previous container
docker stop cix-backend
docker rm cix-backend
docker run -d -p 8000:8000 \
  -e POSTGRES_URL=... \
  -e SECRET_KEY=... \
  -e MIGRATION_MODE=true \  # temporarily revert to SQLite legacy
  --name cix-backend \
  cix-backend:old

# Or: use docker compose down + up with previous image
docker compose down
docker compose up -d cix-backend:previous
```

### 11.3 Rollback Database (if migration broke schema)

```bash
# Rollback one migration step
alembic downgrade -1

# Or: reapply from known good point
alembic upgrade heads  # if heads is known good

# Or: restore from pg_dump backup
pg_dump postgresql://cix_app:PASSWORD@host:5432/cyberintelx > backup.sql
psql postgresql://cix_app:PASSWORD@host:5432/cyberintelx < backup.sql
```

### 11.4 Communication

- Inform stakeholders of downtime window.
- Monitor `/health` and `/metrics` during rollback.
- Verify all pages functional after rollback before re-deploying fixed version.

---
*End of Deployment Guide*