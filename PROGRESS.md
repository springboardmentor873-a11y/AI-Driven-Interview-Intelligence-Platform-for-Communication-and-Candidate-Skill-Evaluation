# Progress (week-wise, per PDF milestones)
Last updated from the authoring session. Backend only; nothing below marked DONE was verified beyond what TESTING.md lists.

## Milestone 1 (Wk 1-2): Core setup
DONE: FastAPI backend, DB schema + Alembic (`0001`-`0003`, PostgreSQL 16 verified), SQLite-to-Postgres data migration, Docker Compose stack (`db`, `redis`, `api`, `frontend`), JWT + refresh rotation, Google/GitHub OAuth2 configured & redirect-verified (`{"google": true, "github": true}`), Gmail STARTTLS SMTP verified (`SMTP_SEND_RESULT: True`), email verification, forgot/reset password, rate limiting + brute-force lockout, HTTP security headers, RBAC + frontend route guards, structured resume workflows, React/Vite/Tailwind frontend, Vitest + Playwright E2E tests, UI wireframes & Mermaid diagrams (`docs/`).
INTERACTIVE CHECK REMAINING: Live browser sign-in through Google & GitHub consent screens (requires user account login).
## Milestone 2 (Wk 3-4): Resume & interview engine
DONE: Ollama (`qwen2.5:1.5b` selected for 15.6 GB RAM / CPU hardware) running in Docker (`--profile ai`) and connected to `api`; layout-aware PDF extraction (single/two-column + embedded hyperlinks + Tesseract OCR fallback for scanned PDFs); Pydantic-validated 2-stage grounded hybrid AI resume extraction (`facts_source` + `insights_source`); personalized LLM question generation (`source: llm`) and conversation-aware adaptive follow-ups (`source: llm_followup`) with labelled fallbacks; Candidate Intelligence Dashboard (`ResumesPage.tsx`) & Interview Room UI (`SpeechSynthesis`, `SpeechRecognition`, `MediaRecorder`, pause/resume, conversation history); PostgreSQL persistence + E2E verified.
## Milestone 3 (Wk 5-6): Speech & monitoring
DONE: Faster-Whisper (`tiny`, `int8` CPU, `ffmpeg` 16kHz PCM decoding, timestamped segments + `word_timestamps=True` acoustic/articulation metrics) local STT + `WS /api/interviews/ws/{id}`; deterministic offline structural grammar analyzer (`analyze_grammar` in `nlp.py` + optional LanguageTool); stem-aware `keyword_relevance`; strict `input_mode` (`"typed"` vs `"spoken"`) gating; consent-based webcam frame analysis (`vision.py` + `POST /api/interviews/{id}/analyze-frame` handling `poor_lighting`, `no_face`, `multiple_faces`, `head_turned`, `head_roll_deg` without fabricating emotion/personality); Pydantic-validated contextual Ollama answer evaluation (`TurnJudgeOut`, `_calibrate_score`, `criterion_status`: `measured`/`ai_assessed`/`estimated`/`inapplicable`/`insufficient_evidence`/`unmeasured`); conversation-wide feedback (`ConversationFeedbackOut`, `question_evaluations`, `improved_answer_example`, `action_plan`, verified resource URLs); redesigned `ResultsPage.tsx` + XML-safe paginated `reports.py` PDF report; `43/43` pytest, `2/2` Vitest, `2/2` consecutive Playwright E2E, and 8-case live AI benchmark verified.
PARTIAL: `pronunciation` uses acoustic clarity & word-probability stability rather than phoneme-level forced alignment (GOP).
## Milestone 4 (Wk 7-8): Analytics, testing, deployment
DONE: Filtered candidate analytics (`/api/analytics/me`), personal best, 30-day consistency, weekly/monthly summaries, observed weaknesses vs linear-trend weak-area predictions with uncertainty disclosure, resume skill-gap recommendations, candidate goals CRUD (`/api/goals`), notification preferences (`/api/notifications/preferences`), background reminder scheduler loop (`main.py`), Redis analytics caching (`cache.py`), Alembic `0004_milestone4` indexes & `rubric_version`, authorized media playback (`/api/interviews/{id}/media`), candidate & recruiter PDF/CSV exports (`candidate_summary_pdf`, `recruiter_compare_pdf`, CSVs), recruiter candidate search/profile/assignment & ethical comparison (behavioral proxies excluded), admin platform/AI/error monitoring UI, production Docker Compose (`docker-compose.prod.yml`) & `DEPLOYMENT.md`.
PENDING: External cloud provisioning (deferred until user selects target cloud/VPS).

## Continuation instructions
1. `frontend/`: Vite + React + TS + Tailwind (charcoal/slate/indigo/teal, Inter). Pages: login, resume, interview room (MediaRecorder, SpeechSynthesis, MediaPipe FaceLandmarker -> `signals` in `/answer`), results, dashboard (Recharts on `/analytics/me`), recruiter compare, admin. Consent screen must call `/consent` with `acknowledged_limitations`.
2. Add `/ws/interviews/{id}` for streaming partial transcripts (reuse `providers.transcribe_file`).
3. Wire `process_reminders` to a scheduler (APScheduler/cron hitting `POST /admin/reminders/run`).
4. Implement OAuth2 provider login (authlib) creating candidate users.
5. Verify on Postgres: `docker compose up`, run `alembic upgrade head`, pytest with `DATABASE_URL` set to Postgres.
## Known issues / limits
- Heuristic thresholds (filler/pace/hesitation) are unvalidated; need calibration against labelled data before any accuracy claims (PDF section 8).
- Redis container exists but is not used; token revocation is DB-backed. No rate limiting yet.
- Resume parsing is keyword/regex based; scanned PDFs rejected (no OCR).

## Final Technical Enhancements (Local Project)
- **Pronunciation & Fluency Engine (`backend/app/pronunciation.py`):** Word-level Faster-Whisper acoustic clarity + reference-text alignment + optional CPU Wav2Vec2 GOP (`PRONUNCIATION_PROVIDER=wav2vec2`); keeps `asr_confidence` separate and marks insufficient audio as `Unmeasured`.
- **Advanced Grammar Engine (`backend/app/grammar_engine.py`):** Self-hosted LanguageTool HTTP (`LANGUATOOL_URL`, optional `--profile languagetool`) with 7-category deterministic Python fallback (`structural_nlp`) returning original sentences, highlighted spans, corrections, and explanations.
- **Firebase Cloud Messaging (`backend/app/fcm.py`, `frontend/public/firebase-messaging-sw.js`, `frontend/src/lib/fcm.ts`):** Opt-in Web Push with `device_tokens` table (Alembic `0005`), `push_enabled` preference, deduplication, and non-sensitive payloads (awaiting Firebase project keys for live delivery).
- **Bounded Concurrency & Locust Suite (`backend/app/concurrency.py`, `backend/tests/load/locustfile.py`):** Verified `1`–`50` user load tests and `AI_ACCURACY_REPORT.md` / `PERFORMANCE_REPORT.md`.

## Final QA Status Summary
- **Completed:** Observable webcam signals (`vision.py` with `face_present`, `head_orientation`, `confidence`, `limitations`), pronunciation assessment (`pronunciation.py` with silence & unsupported-language guards), LanguageTool HTTP + 7-category fallback (`grammar_engine.py` with deduplication), S3-ready media storage & retention (`storage.py`, `POST /api/admin/media/cleanup`), bounded AI concurrency (`concurrency.py`), AI accuracy & Locust benchmarks, and full backend (`54 passed`), frontend (`2 passed`), and Playwright E2E (`1 passed`) suites.
- **Partially Completed / External Setup Required:**
  - **Firebase Cloud Messaging live push delivery:** Implemented backend (`fcm.py`, `device_tokens`, ADC + Service Account support), service worker, and opt-in UI; live delivery awaits `gcloud` ADC login and `FIREBASE_API_KEY` / `FIREBASE_MESSAGING_SENDER_ID` / `FIREBASE_APP_ID` / `FIREBASE_VAPID_KEY` in `.env`.
  - **Wav2Vec2 phoneme GOP & LanguageTool container:** Implemented behind `PRONUNCIATION_PROVIDER=wav2vec2` and `docker compose --profile languagetool`, disabled by default on the 16 GB CPU laptop.
