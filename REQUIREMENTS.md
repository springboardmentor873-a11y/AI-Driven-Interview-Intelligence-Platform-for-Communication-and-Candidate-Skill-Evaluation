# Requirement checklist (source: SmartHire AI PDF)
Legend: DONE = implemented + tested | PARTIAL | TODO

## Module 1 - Auth & RBAC (p.2-3)
- [x] JWT authentication - DONE
- [x] OAuth2 login - DONE: Google & GitHub OAuth2 (`authlib`) + JWT/refresh rotation + email verification + password reset
- [x] Session management (logout revokes token) - DONE
- [x] Secure account mgmt (register, delete account) - DONE
- [x] Candidate: upload resumes, interviews, history, analytics, reports, progress - API DONE (UI TODO)
- [x] Recruiter: candidate analytics, reports, compare, templates, monitor sessions - API DONE (consent-gated)
- [~] Admin: manage users, settings, audit, AI config, platform analytics - API DONE; AI config is stored settings only (provider switching is env-based)
## Module 2 - Resume (p.3-4)
- [x] PDF upload, skill/experience/technology/education extraction, summary - DONE (rule-based; LLM-enhanced when Ollama up)
## Module 3 - Interview generation (p.4)
- [x] HR/Technical/Behavioral/Aptitude, difficulty, domain, resume-aware - DONE (LLM or labelled template fallback)
## Module 4 - Session management (p.4)
- [x] Timer-based workflow, session storage, audio/video upload endpoint with consent - DONE (server side)
- [x] Webcam/microphone capture + MediaRecorder UI - DONE (`InterviewRoomPage.tsx` + consent gate)
## Module 5 - Speech & communication (p.4-5)
- [x] Transcription endpoint & WebSocket (Faster-Whisper `tiny` int8 CPU + `ffmpeg` PCM decoding) - DONE & verified
- [x] Filler words, pace, completeness, hedging (gated to `input_mode == "spoken"`) - DONE
- [~] Grammar - optional LanguageTool (`Unmeasured` when not installed)
- [ ] Pronunciation evaluation - TODO (no phoneme scorer; `asr_confidence` used as clarity proxy)
- [x] Real-time WebSocket (`WS /api/interviews/ws/{id}`) - DONE
## Module 6 - Behavioral & eye tracking (p.5)
- [x] Signals ingestion, consent gating, scoring - DONE server-side
- [x] Observable gaze/head/lighting/visibility (`vision.py` OpenCV/MediaPipe + 5s canvas sampling) - DONE (strictly observable practice indicators; emotion/personality inference excluded)
## Module 7 - Scoring & feedback (p.5-7)
- [x] Exact weights 30/25/30/15, formula, rating bands - DONE (tests in test_rubric.py)
- [x] Strengths, weaknesses, suggestions, practice, learning resources - DONE (topic suggestions, no fabricated links)
## Module 8 - Analytics (p.7)
- [x] Trends, history, skill-wise, score breakdown, ranking, weak-area prediction, goals - DONE (`/api/analytics/me`, `/api/goals`, `DashboardPage.tsx`, `ResultsPage.tsx`)
- [x] Dashboard UI/charts - DONE (Recharts line & bar charts, filters, PDF/CSV exports)
## Module 9 - Notifications & reports (p.7-8)
- [x] In-app notifications, session alerts, reminders (`process_reminders` background loop), SMTP HTML email, PDF & CSV reports - DONE
- [~] Push notifications (FCM) - OPTIONAL / not configured (in-app + SMTP email active)
## Module 10 - Integration/testing/deploy (p.8)
- [x] Pytest suite (44), Alembic (`0001`–`0004`), Dockerfile, compose, prod compose (`docker-compose.prod.yml`), `DEPLOYMENT.md`, CI, Vitest, Playwright E2E, Redis caching, concurrent AI smoke - DONE
- [ ] External cloud provisioning / Sentry - deferred pending target host approval
## Milestones: see PROGRESS.md
## Open items from the stack list: React/Vite/Tailwind/Framer/Recharts frontend, Redis usage (container provided, unused), Piper TTS/browser TTS, WebSockets.
