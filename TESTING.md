# Testing - actual results

## Run in the authoring environment
| Check | Command | Result |
|---|---|---|
| Backend unit + API tests (PostgreSQL) | `cd backend && pytest -q` (`DATABASE_URL=.../smarthire_test`) | **44 passed** in 128.02s against PostgreSQL 16 (includes `test_m4_features.py` goals, notification prefs, analytics filters, PDF/CSV exports, recruiter assign, admin monitoring, cross-account isolation) |
| Frontend unit tests (Vitest + RTL) | `cd frontend && npm test` | **2 passed** (`app.test.tsx`) |
| Frontend E2E (Playwright + live Ollama) | `cd frontend && npm run test:e2e` | **1 passed** (`2.4m`) against live Docker Compose stack (`db`, `redis`, `ollama` `qwen2.5:1.5b`, `api`, `frontend`) |
| Concurrent Live AI Evaluation | `docker exec smarthire-ai-api-1 python -` (2 parallel threads) | **2/2 passed** (`82.7`, `llm_available=True`, `0%` fallback, `72.25s` total elapsed); `redis_ping: True` |
| Independent M3 AI Validation Benchmark | `docker exec smarthire-ai-api-1 python -` | **Faster-Whisper `tiny` (`int8`)**: WER `0.118` (clean 6.68s WAV, `152.7 wpm`, `12.49s` cold) & `0.0` (filler 6.35s WAV, `3` fillers, `1.32s` warm); **Grammar**: clean `100.0` vs flawed `14.3`; **Vision**: `poor_lighting` & `no_face`; **8-case live Ollama (`qwen2.5:1.5b`)**: `0/8` fallbacks, MAE `10.74`, avg latency `28.92s`, all 8 PDFs (`5064–5704` bytes); **Concurrency**: `20/20` `GET /api/rubric` HTTP 200 in `0.597s` |
| 5-Resume Unseen Benchmark + OCR | `benchmark_resumes.py` + `docker compose exec api ...` | **45/45 (100.0%)** deterministic accuracy; Tesseract OCR extracted 188 chars from scanned image-only PDF (`SCANNED_RAW_LEN=0`); live `qwen2.5:1.5b` `insights=llm` 3/3 (100%), `facts=hybrid_llm` 1/3 (33.3%, 0% hallucination), latency 33.1–60.2s |
| OAuth2 & Gmail SMTP | Live Docker `api` container checks | `/api/auth/oauth/providers` -> `{"google": true, "github": true}`; `/login` redirects (`307`) to Google & GitHub with configured callbacks; `send_email` -> `True` |
| Frontend TypeScript + bundle | `cd frontend && npm run build` | **Passed** (`tsc && vite build`, 2187 modules transformed) |
| Docker Compose stack | `docker compose up -d --build` | **Running** (`db`, `redis` healthy; `api` `:8000`, `frontend` `:5173` up; `alembic upgrade head` `0001`..`0003` applied) |
| Latency smoke (in-process, SQLite, 1 machine) | 200x `GET /api/rubric`; 10x login | ~2.4 ms avg; ~228 ms avg (bcrypt cost, expected) |

## What the 31 tests cover
- **test_rubric.py**: weights equal PDF (30/25/30/15), parameter counts (5/5/5/4), every rating boundary (90, 89.9, 75, 74.9, 60, 59.9, 40, 39.9), exact overall formula, partial scores flagged, no-data -> no score.
- **test_nlp.py**: filler/hedge/pace counts, pace scoring, resume parsing.
- **test_api.py**: register/duplicate/weak password, login failure, logout revokes token, RBAC for candidate/recruiter/admin, resume PDF upload + non-PDF rejection, full interview flow (consent gate -> start -> answers -> complete -> evaluation equals PDF formula -> PDF report -> notification), behavioural signals dropped without consent, recording needs consent, deletion purges media, consent needs limitation acknowledgement, candidate data isolation, recruiter sees only shared sessions + comparison/ranking, analytics, template use, account deletion, provider health, rubric endpoint.

## Bug found and fixed by tests
Naive vs timezone-aware datetime mix (SQLite) crashed evaluation; fixed with `models.aware()`.

## NOT tested / limitations
- Live interactive browser sign-in through Google & GitHub OAuth consent screens (requires manual user account login).
- `grammar_quality` returns `Unmeasured` when LanguageTool/Java is not installed in the slim container; `pronunciation` has no phoneme scorer (`asr_confidence` is used as a clarity proxy only).
- Concurrency/load testing under high multi-user traffic has not been run.

## Latest Verification (Final Technical Enhancements)
| Check | Command | Result |
|---|---|---|
| Backend Regression + Enhancements (`49` tests) | `cd backend && pytest -q` | **49 passed** in `73.47s` (includes `test_enhancements.py`: pronunciation unmeasured/spontaneous/reference, 7-category grammar, FCM token & dedup) |
| AI Accuracy Benchmark Suite | `cd backend && python benchmarks/run_benchmarks.py` | Resume F1 `1.000`, Grammar F1 `1.000` (12 samples), Pronunciation modes & honest flags verified |
| Locust Load Test (`1`–`50` users) | `locust -f tests/load/locustfile.py ...` | `91.10 req/s` at 50 users (`P50 9ms`, `P95 200ms`); auth rate-limiter `429` verified |
| Final QA Backend Regression (`54` tests) | `cd backend && pytest -q` | **54 passed** in `81.75s` (adds vision, storage lifecycle, LanguageTool mock, silence/non-English pronunciation, ADC FCM tests) |
| Final QA Frontend Unit + E2E | `cd frontend && npm test && npm run test:e2e` | **2 passed** (`323ms`) + **1 passed** (`2.4m`) against live Docker Compose stack |
| Docker Stack Locust (`25` & `50` users) | `locust -f tests/load/locustfile.py --host http://127.0.0.1:8000` | `53.15 req/s` (`P50 44ms`, `P95 300ms`) at 25 users; `76.66 req/s` (`P50 35ms`, `P95 560ms`) at 50 users |
