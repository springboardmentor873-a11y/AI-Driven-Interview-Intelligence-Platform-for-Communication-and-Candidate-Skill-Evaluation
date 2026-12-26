# SmartHire AI — Phase 2: Production Infrastructure & Dockerization Report

**Date:** 2026-12-26  
**Scope:** Production Dockerfiles (backend & frontend), Gunicorn + WhiteNoise, `/health/` endpoint, Nginx reverse proxy & SPA routing, Docker Compose orchestration, and full container verification.

---

## 1. Infrastructure Architecture

```text
Internet / Local Host (:8080)
        |
        v
+-----------------------------------+
|  frontend (nginx:1.27-alpine)     |
|  - Serves Vite React dist/        |
|  - SPA fallback (try_files)       |
|  - Proxies /api/, /health/,       |
|    /static/ -> backend:8000       |
+-----------------+-----------------+
                  | (internal Docker bridge: smarthire_net)
                  v
+-----------------------------------+        +-----------------------------------+
|  backend (python:3.13-slim)       |        |  celery (same backend image)      |
|  - Gunicorn (gthread, 2 workers)  |        |  - celery -A config worker        |
|  - WhiteNoise static files        |        |  - --concurrency=2                |
|  - GET /health/ DB check          |        |  - Shared media_data volume       |
+--------+-----------------+--------+        +--------+-----------------+--------+
         |                 |                          |                 |
         v                 v                          v                 v
+-----------------+ +-------------------+  (shares db & redis on smarthire_net;
| db              | | redis             |   no public host ports exposed)
| postgres:16-alp | | redis:7-alpine    |
| postgres_data   | | redis_data (AOF)  |
+-----------------+ +-------------------+
```

---

## 2. Docker Services
1. **`db` (`postgres:16-alpine`):** Persistent `postgres_data` volume, `pg_isready` healthcheck, internal network only.
2. **`redis` (`redis:7-alpine`):** Persistent `redis_data` volume with `--appendonly yes`, `redis-cli ping` healthcheck, internal network only.
3. **`backend` (`backend/Dockerfile`):** Runs as non-root `appuser`, waits for PostgreSQL readiness, runs `manage.py migrate --noinput` (`RUN_MIGRATIONS=true`), serves WSGI via Gunicorn + WhiteNoise on port 8000, mounts `media_data:/app/media`, healthcheck on `/health/`.
4. **`celery` (`backend/Dockerfile`):** Same image & environment as `backend`, `RUN_MIGRATIONS=false`, shares `media_data:/app/media`, runs `celery -A config worker -l info --concurrency=2`, healthcheck via `celery -A config inspect ping`.
5. **`frontend` (`frontend/Dockerfile`):** Multi-stage Node 22 build (`VITE_API_BASE_URL=/api`) -> `nginx:1.27-alpine` serving `dist/`, `client_max_body_size 260M`, proxying `/api/`, `/health/`, `/static/` to `backend:8000`.
*(Celery Beat is omitted because the project has no periodic scheduled Celery tasks.)*

---

## 3. Files Created & Modified
- **Created:**
  - [backend/Dockerfile](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/backend/Dockerfile)
  - [backend/entrypoint.sh](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/backend/entrypoint.sh)
  - [backend/gunicorn.conf.py](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/backend/gunicorn.conf.py)
  - [backend/.dockerignore](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/backend/.dockerignore)
  - [frontend/Dockerfile](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/frontend/Dockerfile)
  - [frontend/nginx.conf](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/frontend/nginx.conf)
  - [frontend/.dockerignore](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/frontend/.dockerignore)
  - [docker-compose.yml](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/docker-compose.yml)
  - [.env.prod.example](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/.env.prod.example)
- **Modified:**
  - [backend/requirements.txt](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/backend/requirements.txt) (added `gunicorn>=23,<24`, `whitenoise>=6.8,<7`; updated `redis>=6.1,<7` for `kombu 5.7` `celery inspect` compatibility)
  - [backend/config/settings.py](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/backend/config/settings.py) (WhiteNoise middleware, `STATIC_ROOT`, `STORAGES` for `staticfiles` + S3-ready `default`)
  - [backend/config/urls.py](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/backend/config/urls.py) (`GET /health/`)
  - [backend/apps/accounts/tests.py](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/backend/apps/accounts/tests.py) (added `/health/` 200 & 503 test)

---

## 4. Environment Variables
See [.env.prod.example](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/.env.prod.example). Required secrets (`SECRET_KEY`, `DB_PASSWORD`) have no hardcoded defaults in `docker-compose.yml` (`:?` fails fast if unset).

---

## 5. Docker Build, Container Health, Persistence & Celery Verification
- **Docker Compose Config & Build:** `docker compose config -q` passed; `backend`, `celery`, and `frontend` images built cleanly (`157 static files copied to '/app/staticfiles'`).
- **Container Health (`docker compose ps`):** All 5 services (`db`, `redis`, `backend`, `celery`, `frontend`) reported **`healthy`**.
- **Endpoints Verified via Nginx (`http://127.0.0.1:8080`):**
  - `GET /health/` -> `200 {"status": "ok", "database": "ok"}`
  - `GET /` -> `200`
  - `GET /candidate` (SPA refresh) -> `200`
  - `GET /static/admin/css/base.css` (WhiteNoise) -> `200`
- **Celery & Redis:** `docker compose exec -T celery celery -A config inspect registered` returned `celery@df42c58cde9d: OK` with `run_transcription_task` and `run_video_analysis_task` registered.
- **E2E & Restart Persistence:**
  - Executed Register -> Login -> Resume PDF upload -> Skill extraction -> Interview generation -> Start -> Answer submission (`201`) against the containerized stack.
  - Restarted `backend` and `db` (`docker compose restart backend db`), re-authenticated, and verified resume file download (`200`, 593 bytes) and assessment retrieval (`200`, `technical_score: 33.33`) persisted.

---

## 6. Bug Discovered & Fixed During Docker Verification
- **`redis-py` version incompatibility with `kombu 5.7.0`:** `requirements.txt` originally pinned `redis>=5.2,<6`, which caused `celery inspect` to fail inside the container (`Reason: Redis transport requires redis-py versions 6.1.0 or later. You have 5.3.1`). Updated `requirements.txt` to `redis>=6.1,<7` and rebuilt, resolving `celery inspect` and the Celery healthcheck.

---

## 7. Regression Test Results
- **Backend (`..\venv\Scripts\python.exe manage.py test --settings=config.test_settings`):** **94 tests** ran in `9.579s` — **`OK (skipped=1)`**.
- **Deploy Check (`DEBUG=False`, `ALLOWED_HOSTS=smarthire.example.com`, `manage.py check --deploy --settings=config.settings`):** **`System check identified no issues (0 silenced).`**
- **Frontend (`npm test -- --run` & `npm run build`):** **3 files, 29 tests passed**; production build succeeded.

---

## 8. Commands for Local Dev, Production Docker, and Backup/Recovery

### Local Development (Unchanged)
1. `docker start smarthire-redis`
2. `.\venv\Scripts\Activate.ps1; cd backend; celery -A config worker -l info --pool=solo`
3. `.\venv\Scripts\Activate.ps1; cd backend; python manage.py migrate; python manage.py runserver 127.0.0.1:8000`
4. `cd frontend; npm run dev`

### Docker Compose Start / Verify / Stop
```powershell
# Start (using .env.prod)
docker compose --env-file .env.prod up -d --build

# Verify
docker compose ps
docker compose exec -T celery celery -A config inspect registered
curl.exe -fsS http://127.0.0.1:8080/health/

# Stop (preserves volumes)
docker compose down
```

### Safe PostgreSQL & Media Backup Before Deployment
```powershell
# Backup PostgreSQL
docker compose exec -T db pg_dump -U smarthire_user smarthire_db > backup_$(Get-Date -Format yyyyMMdd_HHmmss).sql

# Restore PostgreSQL (into running db container)
Get-Content backup_file.sql | docker compose exec -T db psql -U smarthire_user -d smarthire_db
```

---

## 9. Remaining Infrastructure Limitations
- TLS/HTTPS termination (reverse proxy / load balancer / Let's Encrypt) is expected at the cloud/host edge in front of port 80/8080.
- Local Docker volume (`media_data`) is used by default until `USE_S3_STORAGE=True` and AWS S3 credentials are configured.
- CI/CD pipeline (`.github/workflows`) and centralized error tracking (Sentry) are not yet added (planned for Phase 3).
