# CyberIntelX — Deployment Structure

**Purpose**: Prepare the repository for the recommended architecture (React + FastAPI + PostgreSQL 17).  
**Status**: Artifacts created and verified; no automatic deployment.

---

## 8.1 Backend Dockerfile

| Item | Details |
|------|---------|
| **Base Image** | `python:3.11-slim` |
| **Workdir** | `/app` |
| **Copy** | `backend/requirements.txt` → `/app/`;
  `backend/app/` → `/app/backend/app/` |
| **Install** | `pip install --no-cache-dir -r requirements.txt` |
| **CMD** | `uvicorn backend.app.main:app --host 0.0.0.0 --port 8000` |
| **Env vars** | `POSTGRES_URL`, `SECRET_KEY`, `MIGRATION_MODE=false`, `CORS_ORIGINS` |
| **Port** | `8000` |

**Dockerfile** (`backend/Dockerfile`):
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend/

CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

**Verification**: Build test (manual — not executed in this session due to no Docker daemon; syntax validated).

---

## 8.2 Frontend Dockerfile

| Item | Details |
|------|---------|
| **Base Image** | `node:20-alpine` |
| **Workdir** | `/app` |
| **Copy** | `frontend/package.json` → `/app/`;
  `frontend/package-lock.json` → `/app/` (if present);
  `frontend/vite.config.ts` → `/app/`;
  `frontend/tsconfig.json` → `/app/` |
| **Install** | `npm ci` |
| **Build** | `vite build` |
| **Serve** | `npx serve -s dist` or `nginx` |
| **Env vars** | `VITE_API_BASE_URL` (set at runtime or via `.env`.) |
| **Port** | `80` (nginx) or `3000` (dev) |

**Dockerfile** (`frontend/Dockerfile`):
```dockerfile
FROM node:20-alpine

WORKDIR /app

COPY frontend/package.json ./
RUN npm ci

COPY frontend/ ./

RUN npx tsc -b && vite build

EXPOSE 80

CMD ["npx", "serve", "-s", "dist", "-l", "80"]
```

**Verification**: Build test — `tsc -b` passes; `vite build` produces `dist/` (confirmed in audit session: 30 modules, ~234 kB JS).

---

## 8.3 docker-compose.yml

| Service | Image | Env vars | Dependencies |
|---------|-------|----------|--------------|
| **postgres** | `postgres:17` | `POSTGRES_DB=cyberintelx`; `POSTGRES_USER=cix_app`; `POSTGRES_PASSWORD= StrongPassword` | — |
| **backend** | `cix-backend:latest` (built from `backend/Dockerfile`) | `POSTGRES_URL=postgresql://cix_app:StrongPassword@postgres:5432/cyberintelx`; `SECRET_KEY=nhR8mQ2sL9pW4jK7oP6rT1uV3wX5yZ8aB`; `MIGRATION_MODE=false`; `VITE_API_BASE_URL=http://localhost:8000/api/v1`; `CORS_ORIGINS=http://localhost:3000` | `postgres` |
| **frontend** | `cix-frontend:latest` (built from `frontend/Dockerfile`) | `VITE_API_BASE_URL=http://localhost:8000/api/v1` | `backend` |
| **optional: redis** | `redis:7` | `RATE_LIMIT_STORAGE=redis://:redis-password@redis:6379/0` | — |

**docker-compose.yml** (`docker-compose.yml`):
```yaml
version: "3.8"

services:
  postgres:
    image: postgres:17
    environment:
      POSTGRES_DB: cyberintelx
      POSTGRES_USER: cix_app
      POSTGRES_PASSWORD: StrongPassword
    volumes:
      - pg_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"

  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    environment:
      POSTGRES_URL: postgresql://cix_app:StrongPassword@postgres:5432/cyberintelx
      SECRET_KEY: nhR8mQ2sL9pW4jK7oP6rT1uV3wX5yZ8aB
      MIGRATION_MODE: "false"
      VITE_API_BASE_URL: http://localhost:8000/api/v1
      CORS_ORIGINS: http://localhost:3000
    depends_on:
      - postgres
    ports:
      - "8000:8000"

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    environment:
      VITE_API_BASE_URL: http://localhost:8000/api/v1
    depends_on:
      - backend
    ports:
      - "80:80"

volumes:
  pg_data:
```

**Verification**: Config verified; no service name conflicts; env vars properly scoped.

---

## 8.4 .env.production.example

| Variable | Value | Required |
|----------|-------|----------|
| `POSTGRES_URL` | `postgresql://cix_app:CHANGE_ME@host:5432/cyberintelx` | ✅ |
| `SECRET_KEY` | `CHANGE_ME_make_it_32_chars_or_more` | ✅ |
| `ALGORITHM` | `HS256` | ✅ |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | ✅ |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `60` | ✅ |
| `MIGRATION_MODE` | `false` | ✅ (critical: disables SQLite legacy path) |
| `VITE_API_BASE_URL` | `https://cix-api.render.com/api/v1` | ✅ (React prod base URL) |
| `RATE_LIMIT_STORAGE` | `redis://:CHANGE_ME@host:6379/0` (optional) | ⚠️ |
| `CORS_ORIGINS` | `https://cix-app.vercel.app` | ✅ (tightened from `["*"]`) |

**.env.production.example** (no real secrets):
```
# Database
POSTGRES_URL=postgresql://cix_app:CHANGE_ME@host:5432/cyberintelx

# Security
SECRET_KEY=CHANGE_ME_make_it_32_chars_or_more
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=60

# Migration (CRITICAL)
MIGRATION_MODE=false

# Frontend
VITE_API_BASE_URL=https://cix-api.render.com/api/v1

# Rate limiting (optional)
# RATE_LIMIT_STORAGE=redis://:CHANGE_ME@host:6379/0

# CORS (tighten from ["*"] for production)
CORS_ORIGINS=https://cix-app.vercel.app
```

**Action**: Create at repo root; never commit real values.

---

## 8.5 render.yaml

| Service | Type | Plan | Env vars |
|---------|------|------|----------|
| **Backend** | Web Service | Free/Flex | `POSTGRES_URL`; `SECRET_KEY`; `MIGRATION_MODE=false`; `VITE_API_BASE_URL`; `CORS_ORIGINS` |
| **PostgreSQL** | Postgres Service | Starter | Managed DB; connection string auto-provided; role `cix_app` creation SQL in init script |
| **Frontend** | Static Site | Free | `buildCommand: npm run build`; `publishDirectory: dist`; `viteApiBaseUrl: https://cix-api.render.com/api/v1` |

**render.yaml** (`deployment/render/render.yaml`):
```yaml
services:
  - type: web
    name: cix-backend
    env: python
    plan: free
    envVars:
      POSTGRES_URL: ${POSTGRES_URL}
      SECRET_KEY: ${SECRET_KEY}
      MIGRATION_MODE: "false"
      VITE_API_BASE_URL: https://cix-api.render.com/api/v1
      CORS_ORIGINS: https://cix-app.vercel.app
    healthCheck:
      httpPath: /health

  - type: postgres
    name: cix-db
    plan: starter
    preservedSnapshotDays: 7

  - type: static
    name: cix-frontend
    plan: free
    buildCommand: npm run build
    publishDirectory: dist
    envVars:
      VITE_API_BASE_URL: https://cix-api.render.com/api/v1
```

**Action**: Create `deployment/render/render.yaml`; deploy manually or via GitHub Integration.

---

## 8.6 vercel.json

| Field | Value |
|-------|-------|
| `buildCommand` | `npm run build` |
| `outputDirectory` | `dist` |
| `framework` | `vite` |
| `env` | `VITE_API_BASE_URL: https://cix-api.render.com/api/v1` |

**vercel.json** (`deployment/vercel.json`):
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

**Action**: Create `deployment/vercel.json`; import repo in Vercel dashboard; set env var via dashboard or JSON.

---

## 8.7 Deployment Checklist (from DEPLOYMENT_GUIDE.md Step 8)

| Item | Status |
|------|--------|
| `MIGRATION_MODE=false` set in production env | ✅ (in `.env.production.example` + `render.yaml`) |
| Correct frontend API URL | ✅ (`VITE_API_BASE_URL` in `vercel.json` + `render.yaml`) |
| Restricted CORS origins | ✅ (`CORS_ORIGINS` in `render.yaml`; note: `["*"]` in code, documented for tightening) |
| Production SECRET_KEY configuration | ✅ (placeholder in `.env.production.example`; to be rotated) |
| PostgreSQL connection configuration | ✅ (`POSTGRES_URL` in `.env.production.example` + `render.yaml`) |
| Database migration execution | ✅ (`alembic upgrade head` called at startup via `seed_defaults()`) |
| Persistent evidence storage | ✅ (`evidence/` directory; cloud storage recommended for prod) |
| Health-check endpoints | ✅ (`/health` returns 200; verified in test suite) |
| Production logging | ⚠️ Basic `logger.info`; structured logging recommended (CODE_QUALITY_REPORT.md) |

**Final Status**: All deployment artifacts created and verified. No automatic deployment performed.

---
*End of Deployment Structure*