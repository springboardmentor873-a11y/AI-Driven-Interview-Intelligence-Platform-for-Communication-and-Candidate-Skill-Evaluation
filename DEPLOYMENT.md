# SmartHire AI — Production Deployment Guide

## 1. Architecture & Resource Requirements
| Service | Role | Minimum CPU / RAM | Storage | Notes |
|---|---|---|---|---|
| `frontend` (Nginx + React) | SPA static assets + `/api/` reverse proxy | 0.25 vCPU / 128 MB | < 50 MB | `proxy_read_timeout 180s` for CPU AI |
| `api` (FastAPI + Faster-Whisper + OpenCV) | REST/WS API, STT (`tiny` `int8`), Vision, PDF | 2 vCPU / 2 GB RAM | ~2.5 GB image | Runs Alembic `upgrade head` before start |
| `ollama` (`qwen2.5:1.5b`) | Local LLM inference (questions, eval, resume) | 4+ vCPU / 4 GB RAM | ~1.5 GB model | Optional `--profile ai`; graceful fallback if off |
| `db` (PostgreSQL 16) | Persistent relational store | 1 vCPU / 512 MB | 5+ GB | Internal network only; never expose `:5432` publicly |
| `redis` (Redis 7) | Analytics & dashboard cache | 0.25 vCPU / 128 MB | 256 MB | Internal network only; graceful no-op fallback |

## 2. Free-Tier vs Self-Hosted VPS Trade-Offs
- **Frontend**: Deployable on **Vercel**, **Cloudflare Pages**, or **Netlify** (free tier) with `/api/*` proxied to the backend.
- **Database & Cache**: **Neon** or **Supabase** (free PostgreSQL 16) + **Upstash** (free Redis).
- **Backend + AI (`api` + `ollama` + `faster-whisper`)**: Free serverless PaaS tiers (512 MB RAM, 30s request timeouts) **cannot** run local Ollama (`qwen2.5:1.5b`) + Faster-Whisper simultaneously. Recommended zero/low-cost options:
  1. **Oracle Cloud Always Free ARM/AMD VM** or **single Linux VPS** running `docker compose -f docker-compose.prod.yml --profile ai up -d --build` behind **Caddy** or **Nginx + Let's Encrypt** for automatic HTTPS.
  2. Split deployment: deploy `frontend` + `api` (`WITH_AI=false`) on free PaaS with `LLM_PROVIDER=none`, or point `OLLAMA_URL` over a private WireGuard/Tailscale tunnel to a self-hosted GPU/CPU node.

## 3. Production Deployment Steps
1. Configure `.env` from `.env.example` with strong `SECRET_KEY`, `POSTGRES_PASSWORD`, `CORS_ORIGINS=https://your-domain`, `FRONTEND_URL=https://your-domain`, `BACKEND_URL=https://your-domain`, Google/GitHub OAuth callbacks, and Gmail SMTP credentials.
2. Run migrations: `docker compose -f docker-compose.prod.yml run --rm api alembic upgrade head`
3. Start stack: `docker compose -f docker-compose.prod.yml --profile ai up -d --build`
4. Verify health: `GET https://your-domain/api/health` and `GET https://your-domain/api/interviews/health/providers` (authenticated).

## 4. Backup & Recovery
- **PostgreSQL backup**: `docker compose -f docker-compose.prod.yml exec -T db pg_dump -U $POSTGRES_USER smarthire > backup_$(date +%F).sql`
- **PostgreSQL restore**: `cat backup.sql | docker compose -f docker-compose.prod.yml exec -T db psql -U $POSTGRES_USER -d smarthire`
- **Media backup**: Archive the `media` Docker volume (`/data/media`).
