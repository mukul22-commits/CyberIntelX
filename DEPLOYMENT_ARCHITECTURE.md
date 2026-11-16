# CyberIntelX — Deployment Architecture

**Recommended Architecture**: React (Vite) + FastAPI (Python) + PostgreSQL 17  
**Target Production**: HTTPS + Custom Domains + CI/CD  
**Deployment Platform**: Vercel (frontend) + Render/Railway (backend+DB)  
**Estimated Cost**: $25–$80/month (depending on traffic and storage needs)

---

## Architecture Overview

```
+---------------------+       +--------------------------+
|  Vercel (Frontend) |<----->|  Render / Railway (Backend) |
|  - Serves SPA       | HTTPS |  - uvicorn backend.app.main:app |
|  - Vite build output|       |  - PostgreSQL 17 (managed or self-host) |
|  - VITE_API_BASE_URL|       |  - Rate limiting, CORS, security headers |
+----------+----------+       +--------+----------+----------+
           |                         |
           |   HTTPS + Custom       |  Environment vars:
           |   Domain (Vercel/Render)|  .env.production
           |                         |
+----------v----------+      +----------------------v----------------------+
|  Nginx Reverse      |----->|  PostgreSQL 17          |  (Render or self-host) |
|  Proxy (optional)  |      |  - cyberintelx database|  - 31 tables, 15-migration chain |
|  - Serves static   |      |  - Evidence file storage |  - Roles: cix_app, cix_migrator, cix_readonly |
|    assets          |      |  - WAL mode enabled   |  - connection string in env |
+---------------------+      +----------------------+----------------------+

+----------------------+      +----------------------+
|  Redis (optional)    |----->|  Storage (S3 / MinIO)|
|  - Rate limit store  |      |  - Evidence files     |
|  - Session cache     |      |  - Max 10MB per file  |
|  - Celery broker (if)|      |  - Not on local disk  |
|    enabled           |      +----------------------+
+----------------------+
```

---

## Component Details

### 1. Frontend (React + TypeScript + Vite)

| Item | Details |
|------|---------|
| **Framework** | React 18 + TypeScript + Vite 5 |
| **Build Command** | `npm run build` (produces `dist/` with ~234 kB JS, 30 modules) |
| **Start Command** | `npx serve dist` or serve via Nginx/Vercel |
| **Entry Point** | `frontend/src/main.tsx` → `AuthProvider` → `Routes` |
| **Routing** | `react-router-dom`; role-based `<Route>` guards via `RoleGuard` component |
| **API Client** | `frontend/src/lib/api.ts`; `VITE_API_BASE_URL` env var; FormData upload; `download()` helper; shared refresh promise |
| **State** | React `useState` + `useEffect`; `useAuth()` context for auth; no Redux (simple app) |
| **Styling** | Custom CSS (`App.css`, `index.css`); no Tailwind; professional dark theme |
| **Responsive** | Mobile-first grid; `grid-template-columns: repeat(auto-fit, minmax(280px, 1fr))` |
| **Error States** | `Status` component (loading/error/empty); all new pages have empty/loading/error |
| **MFA** | `Login.tsx` with `completeMfa` flow; TOTP code input when `mfa_required` |
| **Environment** | `VITE_API_BASE_URL` (production); fallback to `/api` Vite proxy for dev |

**Vercel Configuration** (`vercel.json`):
```json
{
  "buildCommand": "npm run build",
  "outputDirectory": "dist",
  "framework": "vite",
  "env": {
    "VITE_API_BASE_URL": "https://cix-api.render.com/api/v1"
  }
}
```

---

### 2. Backend (FastAPI)

| Item | Details |
|------|---------|
| **Framework** | FastAPI 0.109+; Python 3.11 |
| **Entry Point** | `backend/app/main.py`; app factory with CORS, security headers, limiter |
| **Database** | SQLAlchemy 2.x; async engine (development) → sync (production via env.py); PostgreSQL 17 |
| **Migrations** | Alembic 1.13+; 15-migration chain applied; `seed_defaults()` called at startup with try/except |
| **API Prefix** | `/api/v1`; `/health`, `/metrics` at root |
| **Rate Limiting** | `slowapi`; in-memory storage by default; `RATE_LIMIT_STORAGE` env var for Redis |
| **Security Middleware** | CORS, security headers (X-Content-Type-Options, X-Frame-Options, etc.) |
| **CORS** | `["*"]` dev; tighten to specific origins for production |
| **Rate Limits** | `OFFICER_RATE_LIMIT` (e.g., "10/minute"); `ADMIN_RATE_LIMIT` ("30/minute"); `PUBLIC_RATE_LIMIT` ("5/minute") |
| **Pydantic** | V2 models; enums for category, priority, status, role; `model_config = {"alias_generator": ...}` |

**Dockerfile** (recommended):
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY backend/ requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ backend/
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

### 3. Database (PostgreSQL 17)

| Item | Details |
|------|---------|
| **Engine** | PostgreSQL 17 (managed: Render, Railway, Supabase; or self-host on EC2/DO) |
| **Database Name** | `cyberintelx` |
| **Roles** | `cix_app` (app tier), `cix_migrator` (migration tier), `cix_readonly` (read-only) |
| **Connection String** | `postgresql://cix_app:PASSWORD@host:5432/cyberintelx` |
| **Schema** | 31 tables; ENUM types: `UserRole`, `CasePriority`, `CaseStatus`, `ComplaintCategory`, `ComplaintStatus`, `IOCSeverity`, `IOCType`, `AlertStatus`, `ReportStatus` |
| **Migrations** | Alembic; 15-migration chain + 2 pending (016 intel_feed, 017 alert_enhancements) |
| **Backups** | Daily automated (provider); additionally `pg_dump > backup.sql` |
| **Read Replica** | Optional: `cix_readonly` role for analytics offload |
| **Post-Hook** | `alembic upgrade head` on startup (app.py calls `seed_defaults` with try/except) |

**Render.com PostgreSQL Setup**:
1. Create new PostgreSQL database
2. Set connection string as `POSTGRES_URL` env var
3. Enable SSL (`postgresql://user:pass@host:5432/db?sslmode=require`)
4. Add `cix_migrator` role for alembic: `CREATE ROLE cix_migrator LOGIN PASSWORD '…' NOINHERIT;`
5. Grant: `GRANT ALL ON SCHEMA public TO cix_app; GRANT USAGE ON SCHEMA public TO cix_readonly;`

---

### 4. Reverse Proxy (Nginx — optional but recommended)

| Item | Details |
|------|---------|
| **Purpose** | TLS termination; static asset serving; proxy `/api` → FastAPI; custom domains |
| **Configuration** | See `nginx.conf` example below |
| **HTTPS** | Let's Encrypt via Certbot or provider-managed (Vercel/Render) |
| **Health Checks** | `/health` → 200 OK; `/metrics` → 200 Prometheus metrics |

**Nginx Configuration** (`nginx.conf`):
```nginx
http {
  sendfile on;
  types {
    application/json json;
    text/css css;
    application/javascript js;
    image/* png;
  }

  server {
    listen 443 ssl;
    ssl_certificate /etc/ssl/cert.pem;
    ssl_certificate_key /etc/ssl/key.pem;
    ssl_protocols TLSv1.3 TLSv1.2;
    ssl_ciphers HIGH:!aNULL:!MD5;

    # Frontend (React SPA)
    location / {
      root /app/dist;
      try_files $uri $uri/ /index.html;
      expires 30d;
    }

    # Backend API
    location /api/ {
      proxy_pass http://backend:8000;
      proxy_set_header Host $host;
      proxy_set_header X-Real-IP $remote_addr;
      proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
      proxy_set_header X-Forwarded-Proto $scheme;
      add_header X-Content-Type-Options "nosniff";
      add_header X-Frame-Options "DENY";
    }

    # Metrics
    location /metrics {
      proxy_pass http://backend:8000;
      add_header Content-Type "text/plain";
    }

    # Health
    location /health {
      proxy_pass http://backend:8000;
      add_header Content-Type "application/json";
    }
  }
}
```

---

### 5. Environment Configuration

| Variable | Value | Required |
|----------|-------|----------|
| `POSTGRES_URL` | `postgresql://cix_app:PASSWORD@host:5432/cyberintelx` | ✅ |
| `SECRET_KEY` | Production-strong random string (32+ chars) | ✅ |
| `ALGORITHM` | `HS256` | ✅ |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | ✅ |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `60` | ✅ |
| `MIGRATION_MODE` | `false` (production) | ✅ |
| `VITE_API_BASE_URL` | `https://cix-api.render.com/api/v1` | ✅ (React) |
| `RATE_LIMIT_STORAGE` | `redis://:password@host:6379/0` (optional) | ⚠️ |
| `CORS_ORIGINS` | `https://your-domain.com` (comma-separated) | ⚠️ (tighten from `["*"]`) |
| `FEEDPARSER_PIN` | `feedparser==6.0.12` (already in requirements) | ✅ |

**.env.production.example** (no real secrets):
```
# Database
POSTGRES_URL=postgresql://cix_app:CHANGE_ME@localhost:5432/cyberintelx

# Security
SECRET_KEY=changeme-in-production-make-it-32-chars-or-more
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=60

# Migration
MIGRATION_MODE=false

# Frontend
VITE_API_BASE_URL=https://cix-api.render.com/api/v1

# Rate limiting (optional)
RATE_LIMIT_STORAGE=redis://:CHANGE_ME@localhost:6379/0

# CORS
CORS_ORIGINS=https://cix-app.vercel.app
```

---

### 6. CI/CD Pipeline (Recommended)

| Stage | Command | Purpose |
|-------|---------|---------|
| **Lint** | `pip-audit -r backend/requirements.txt --fail-on=high` | Dependency security |
| **Test** | `python -m pytest backend/tests -q` | Backend unit/integration |
| **Frontend Build** | `npm run build` | Vite production build |
| **Frontend Lint** | `npm run lint` | TypeScript + ESLint (if configured) |
| **Docker Build** | `docker build -t cix-backend .` | Backend image |
| **Docker Push** | `docker push registry.example.com/cix-backend` | Push to registry |
| **Deploy** | `vercel deploy` or `render service create` | Production deployment |

**GitHub Actions** (example `.github/workflows/ci.yml`):
```yaml
name: CI

on:
  push:
    branches: [main]
  pull_request:

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: "3.11"}
      - run: pip install -r backend/requirements.txt
      - run: python -m pytest backend/tests -q

  build:
    needs: test
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: npm ci
      - run: npm run build
      - run: pip-audit -r backend/requirements.txt --fail-on=high

  deploy:
    needs: build
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    steps:
      - uses: amondnet/vercel-action@v20
        with: vercel-token ${{ secrets.VERCEL_TOKEN }}
      - run: render service create --from-git backend...
```

---

## Production Readiness Checklist

| Item | Status | Action |
|------|--------|--------|
| Dockerfiles for backend + frontend | ❌ Not created | Create `backend/Dockerfile`, `frontend/Dockerfile` |
| docker-compose.yml for local dev | ❌ Not created | Define services: postgres, backend, frontend, optional redis |
| `.env.production` with real values | ❌ Not created | Populate from secret manager; never commit |
| CORS tightened from `["*"]` | ❌ Not done | Set to specific origins |
| `RATE_LIMIT_STORAGE` configured | ❌ Not done | Set to Redis for persistence |
| SSL/HTTPS configured | ⚠️ Provider-managed (Vercel/Render) | Verify domains have valid certs |
| Database backups automated | ⚠️ Provider-dependent | Enable daily pg_dump or third-party |
| Health checks (`/health`, `/metrics`) | ✅ | Already implemented |
| Rate limiting 429 handling | ✅ | `ApiError(429, ...)` in client |
| Alembic migration head applied | ✅ | `seed_defaults()` at startup with try/except |
| Feedparser in requirements | ✅ | `feedparser==6.0.12` already added |
| No hardcoded secrets in committed code | ✅ | `.env` gitignored; rotate `SECRET_KEY` |
| MFA flow tested end-to-end | ⚠️ Partial | React UI added; backend supported; needs test |
| PDF report generation (if needed) | ❌ Not in API | Documented gap; CSV functional |
| Chain-of-custody API (if needed) | ❌ Not implemented | Use audit_log queries; add endpoint if required |

---
*End of Deployment Architecture*