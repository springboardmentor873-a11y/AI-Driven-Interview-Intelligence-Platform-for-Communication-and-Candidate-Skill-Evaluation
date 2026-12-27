# SmartHire AI — Production Deployment Guide

> **Architecture Note:** SmartHire AI serves both its **FastAPI REST API** (`/api/v1/*`) and its **Stitch HTML/Tailwind frontend templates** (`/`, `/live-mock-interview`, `/analytics`, `/candidate-assessment-report`, etc.) from a single FastAPI application. There is no separate React build step required.

---

## 1. Pre-Deployment Security Checklist
- Generate a strong random `SECRET_KEY`:
  ```bash
  python -c "import secrets; print(secrets.token_urlsafe(64))"
  ```
- Never commit `.env` or `.env.production` to Git.
- Set strict HTTPS origins in `CORS_ORIGINS` (never `*` in production).
- Keep `OPENAI_API_KEY`, `GEMINI_API_KEY`, `SECRET_KEY`, and database passwords strictly in server-side environment variables — never in HTML/JS files.
- Set `ENABLE_DOCS=false` in public production environments if you want `/docs` and `/redoc` disabled.

---

## 2. Option A — Deploy with Docker Compose (VPS / VM / On-Prem)

1. Copy the production env template and populate secrets:
   ```bash
   cp .env.production.example .env.production
   ```
2. Build and start PostgreSQL + SmartHire AI:
   ```bash
   docker compose --env-file .env.production up -d --build
   ```
3. Verify services and health:
   ```bash
   docker compose ps
   curl -fsS http://localhost:8000/health
   ```
4. Check logs:
   ```bash
   docker compose logs -f app
   ```
5. Put a TLS reverse proxy (Caddy, Nginx, or Cloudflare) in front of port `8000` so HTTPS is enabled (required for browser **microphone** and **webcam** APIs in production!).

---

## 3. Option B — Deploy on Render (Cloud Blueprint)

1. Push this repository to GitHub/GitLab.
2. In Render, choose **New → Blueprint** and select the repo containing [`render.yaml`](./render.yaml).
3. Render automatically provisions:
   - Managed **PostgreSQL** (`smarthire-postgres`)
   - Docker web service (`smarthire-ai`) with `SECRET_KEY` auto-generated and `DATABASE_URL` injected securely
4. Optionally add `OPENAI_API_KEY` (for Whisper STT) and `GEMINI_API_KEY` in the service's Environment tab.
5. Update `CORS_ORIGINS` to your final custom HTTPS domain.
6. Verify `/health` returns `{"api_status":"healthy","database":{"status":"connected",...}}`.

---

## 4. Database Migrations (Alembic)

Migrations run automatically via `backend/entrypoint.sh` (`alembic upgrade head`). To run or generate migrations manually:

```bash
cd backend
alembic current
alembic upgrade head
# After changing SQLAlchemy models:
alembic revision --autogenerate -m "describe_change"
```

---

## 5. Post-Deployment Verification Checklist
- [ ] `GET /health` returns HTTP `200` with `dialect: "postgresql"`.
- [ ] Register, log in, and confirm JWT protects `/api/v1/users/me`.
- [ ] Upload a resume, generate a mock interview, and complete a full session.
- [ ] Verify HTTPS allows browser microphone (STT) and optional webcam (eye-contact tracking).
- [ ] Confirm `/analytics`, `/candidate-assessment-report`, PDF download (`/report/pdf`), and notification bell all work cleanly.
