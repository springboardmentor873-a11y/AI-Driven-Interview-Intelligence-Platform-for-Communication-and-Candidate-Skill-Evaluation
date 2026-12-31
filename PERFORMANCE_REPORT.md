# SmartHire AI — Performance & Load Testing Report

**Tool:** Locust (`backend/tests/load/locustfile.py`) with `psutil` resource guard.  
**Test Target:** Local FastAPI (`uvicorn`) + SQLite (`load_test.db`), `LLM_PROVIDER=none`, 16 GB RAM Windows laptop.  
**Important Distinction:** These numbers measure **single-node local laptop capacity** and verify bounded concurrency / rate-limiting behavior; production multi-user capacity requires multi-worker Gunicorn/Uvicorn + PostgreSQL 16 + Redis 7 + dedicated AI workers.

---

## 1. Lightweight API Load Test (`LightweightApiUser`)
Endpoints: `/api/health`, `/api/rubric`, `/api/auth/register`, `/api/auth/login`, `/api/auth/me`, `/api/analytics/me`, `/api/interviews`, `/api/goals`, `/api/notifications`.

| Concurrent Users | Total Requests | Req/s (RPS) | P50 (ms) | P95 (ms) | P99 (ms) | Error Rate | System CPU / RAM |
|---:|---:|---:|---:|---:|---:|---:|---|
| **1** | 8 | 1.39 | 8 | 2861 | 2861 | 0.00% | CPU 64.0% / RAM 93.6% |
| **5** | 2 | 0.39 | 5100 | 5100 | 5100 | 0.00% | CPU 57.2% / RAM 94.2% |
| **10** | 87 | 15.21 | 7 | 59 | 5000 | 14.94% *(429 rate-limit)* | CPU 25.7% / RAM 93.4% |
| **25** | 280 | 48.06 | 8 | 110 | 140 | 17.86% *(429 rate-limit)* | CPU 28.6% / RAM 93.4% |
| **50** | 534 | 91.10 | 9 | 200 | 400 | 18.73% *(429 rate-limit)* | CPU 26.3% / RAM 92.7% |

> **Key Finding:** At 10–50 concurrent users from one localhost IP, **100% of failures were expected HTTP `429 Too Many Requests`** from the IP sliding-window rate limiter on `/api/auth/register` (10/min) and `/api/auth/login`, proving brute-force protection holds under load while read endpoints sustained **91.10 req/s** at **P50 = 9 ms, P95 = 200 ms**.

## 2. Heavy AI / PDF Workload (`HeavyAiUser`, 5 Concurrent Users)
- **Measured:** `10` auth requests (`135.77 req/s`, P50 `24 ms`, P95 `54 ms`), all blocked at `429` by the `/api/auth/register` IP rate limiter before hitting heavy AI endpoints.
- **Bounded AI Concurrency (`app/concurrency.py`):** Heavy endpoints (`/transcribe`, `/complete`) are guarded by `BoundedSemaphore(MAX_AI_CONCURRENCY=2)` with `AI_QUEUE_TIMEOUT_SECONDS=8.0`, returning HTTP `503` with `Retry-After: 5` under saturation to prevent OOM on 16 GB hosts.

## 3. Production-Like Docker Compose Stack (PostgreSQL 16 + Redis 7)
Measured against `http://127.0.0.1:8000` (`smarthire-ai-api-1` + `db` + `redis` + `ollama`):

| Concurrent Users | Total Requests | Req/s (RPS) | P50 (ms) | P95 (ms) | P99 (ms) | Error Rate | System CPU / RAM |
|---:|---:|---:|---:|---:|---:|---:|---|
| **25** | 134 | 53.15 | 44 | 300 | 320 | 37.31% *(expected `429` auth rate-limit)* | CPU 79.9% / RAM 93.7% |
| **50** | 385 | 76.66 | 35 | 560 | 890 | 25.97% *(expected `429` auth rate-limit)* | CPU 66.8% / RAM 95.1% |
