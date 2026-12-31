# SmartHire AI — Production Deployment Guide

## 1. Architecture & Resource Requirements
| Service | Role | Minimum CPU / RAM | Storage | Notes |
|---|---|---|---|---|
| `frontend` (Nginx + React) | SPA static assets + `/api/` reverse proxy | 0.25 vCPU / 128 MB | < 50 MB | `proxy_read_timeout 180s` for CPU AI |
| `api` (FastAPI + Faster-Whisper + OpenCV) | REST/WS API, STT (`tiny` `int8`), Vision, PDF | 2 vCPU / 2 GB RAM | ~2.5 GB image | Runs Alembic `upgrade head` before start |
| `ollama` (`qwen2.5:1.5b`) | Local LLM inference (questions, eval, resume) | 4+ vCPU / 4 GB RAM | ~1.5 GB model | Optional `--profile ai`; graceful fallback if off |
| `db` (PostgreSQL 16) | Persistent relational store | 1 vCPU / 512 MB | 5+ GB | Internal network only; never expose `:5432` publicly |
| `redis` (Redis 7) | Analytics & dashboard cache | 0.25 vCPU / 128 MB | 256 MB | Internal network only; graceful no-op fallback |

## 2. ₹0 Free Cloud Architecture (Vercel + Render + Supabase + Upstash)
- **Frontend**: **Vercel** (free Hobby tier) — Root Directory: `frontend`, Build: `npm run build`, Output: `dist`, `VITE_API_BASE_URL=https://<render-app>.onrender.com`.
- **Database & Private Object Storage**: **Supabase** (free tier: 500 MB PostgreSQL 16 + 1 GB private storage bucket `smarthire-media`). Use Supabase's **Session Pooler IPv4 URI** (`postgresql+psycopg://postgres.<ref>:<pw>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require`) for `DATABASE_URL`.
- **Redis Cache**: **Upstash** (free tier: `rediss://default:<token>@<endpoint>.upstash.io:6379`).
- **Backend API**: **Render** (free Web Service, 512 MB RAM) using [`render.yaml`](render.yaml) (`pip install -r requirements.txt`, `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`). Heavyweight local packages (`faster-whisper`, `mediapipe`, `opencv`, `ollama`) are omitted on 512 MB free instances; `LLM_PROVIDER=openai_compat` supports free remote inference (e.g., Groq free API key) with automatic rule-based fallback when unset.
- **Full Local AI Profile (`api` + `ollama` + `faster-whisper`)**: Preserved unchanged in `docker-compose.yml` and `docker-compose.prod.yml` for local Docker or a Linux VM (4–16 GB RAM).

## 3. AWS EC2 + Vercel/Netlify Production Deployment
1. **AWS EC2 Sizing & Security Group**:
   - **Recommended EC2 Instance**: Ubuntu 24.04 LTS on `t3.large` (2 vCPU / 8 GB RAM, 30 GB gp3) for `qwen2.5:1.5b` or `t3.xlarge` (4 vCPU / 16 GB RAM, 40 GB gp3) for `qwen2.5:7b` (`WITH_AI=true`). Free-tier `t2.micro`/`t3.micro` (1 GB RAM) cannot run Faster-Whisper + Ollama.
   - **Security Group inbound rules**: allow only TCP `80`, `443` (public HTTP/HTTPS via Caddy) and `22` (restricted to your admin IP). Never expose `5432` (PostgreSQL), `6379` (Redis), or `11434` (Ollama).
2. **Backend Environment (`.env` on EC2)**:
   - Configure strong `SECRET_KEY`, `POSTGRES_PASSWORD`, `ENVIRONMENT=production`, `DEMO_LOGIN_ENABLED=false`, `DOMAIN=api.yourdomain.com`, `TRUSTED_HOSTS=api.yourdomain.com`, `CORS_ORIGINS=https://your-frontend.vercel.app`, `FRONTEND_URL=https://your-frontend.vercel.app`, `BACKEND_URL=https://api.yourdomain.com`, Google/GitHub OAuth callbacks, and Gmail SMTP credentials.
3. **Start Production Stack on EC2**:
   - Run migrations: `docker compose -f docker-compose.prod.yml run --rm api alembic upgrade head`
   - Start services with Caddy HTTPS: `docker compose -f docker-compose.prod.yml --profile ai up -d --build`
   - Pull Ollama model: `docker compose -f docker-compose.prod.yml exec ollama ollama pull qwen2.5:1.5b` (or `qwen2.5:7b` on `t3.xlarge`)
   - Verify liveness & readiness: `GET https://api.yourdomain.com/api/health` and `GET https://api.yourdomain.com/api/ready`
4. **Frontend on Vercel or Netlify**:
   - Root directory: `frontend/` (includes `vercel.json` and `netlify.toml` SPA fallback rewrites + security headers).
   - Set environment variable `VITE_API_BASE_URL=https://api.yourdomain.com`.

## 4. Backup & Recovery
- **Automated script**: `./scripts/backup.sh ./backups` (dumps PostgreSQL `pgdata` + archives `/data/media`).
- **Restore script**: `./scripts/restore.sh ./backups/db_<stamp>.sql ./backups/media_<stamp>.tar.gz`.

## 5. Firebase Cloud Messaging (Browser Push) Setup
Push notifications are **strictly opt-in** and disabled until Firebase environment variables are configured:
1. Create a free Firebase project at [console.firebase.google.com](https://console.firebase.google.com/) and register a Web App.
2. Under **Project Settings -> Cloud Messaging -> Web Push certificates**, generate a **VAPID key pair**.
3. Under **Project Settings -> Service accounts**, generate a private key JSON file (`FIREBASE_CREDENTIALS_PATH=/run/secrets/firebase-sa.json` or `FIREBASE_CREDENTIALS_JSON`).
4. Set `FIREBASE_API_KEY`, `FIREBASE_AUTH_DOMAIN`, `FIREBASE_PROJECT_ID`, `FIREBASE_STORAGE_BUCKET`, `FIREBASE_MESSAGING_SENDER_ID`, `FIREBASE_APP_ID`, and `FIREBASE_VAPID_KEY` in `.env` (never commit `.env` or service account JSON).
5. **Localhost vs Production:** Service workers (`/firebase-messaging-sw.js`) work on `http://127.0.0.1` / `http://localhost` for local testing, and **require HTTPS** in production.

## 6. Optional Self-Hosted LanguageTool Grammar Service
To enable full LanguageTool grammar checking in Docker without adding Java to the `api` container:
```bash
docker compose --profile ai --profile languagetool up -d
# Set LANGUATOOL_URL=http://languagetool:8010/v2/check in .env
```
When `LANGUATOOL_URL` is unset or unreachable, SmartHire AI falls back transparently to `grammar_engine.py` (`structural_nlp`).

## 7. Media Storage & Retention Policy
- Recordings are stored under `MEDIA_DIR` (`backend/app/storage.py`, `LocalMediaStorage`) with path-traversal protection and content-type validation (`video/webm`, `audio/webm`, `audio/ogg`, `audio/wav`, `video/mp4`).
- Default retention is `MEDIA_RETENTION_DAYS=90`; administrators can trigger `POST /api/admin/media/cleanup` to purge expired session directories.
- Set `STORAGE_BACKEND=s3`, `S3_BUCKET`, and `S3_REGION` when wiring an `S3MediaStorage` adapter in cloud deployments.
