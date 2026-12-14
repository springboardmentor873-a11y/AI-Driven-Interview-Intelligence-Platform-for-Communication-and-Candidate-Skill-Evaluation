# SmartHire AI — AI-Driven Interview Intelligence Platform

SmartHire AI is an AI-powered mock interview and candidate assessment platform. It helps candidates practise role-specific interviews and receive structured feedback, while giving authorized recruiters access to candidate assessment information.

This README summarizes the project across all three completed milestones. **Milestones 1 and 2 are documented briefly; Milestone 3 is described in detail and includes the latest application screenshots.**

---

## Project Milestones

### Milestone 1 — Platform Foundation

Milestone 1 established the core application and backend foundation.

Key capabilities:
- User registration and login.
- Authentication using JWT-based access and refresh-token flows.
- Role-based access control for candidates, recruiters, and administrators.
- User and role management.
- PostgreSQL database integration and schema migrations.
- Initial frontend/backend application structure and Docker-based development environment.

**Outcome:** A secure foundation on which the interview and assessment workflows could be built.

### Milestone 2 — Resume Intelligence & AI Interview Workflow

Milestone 2 introduced the candidate-facing interview experience.

Key capabilities:
- Resume upload and parsing for PDF/DOCX files, with structured skill extraction.
- AI-generated, role-specific interview questions using candidate resume and selected interview track/difficulty.
- Interview session creation, question navigation, timers, and answer persistence.
- Candidate dashboard, interview history, and assessment report.
- AI evaluation of submitted answers, including question-level scores, strengths, improvement suggestions, and benchmark answers.
- Recruiter candidate directory and administrative views.

**Outcome:** Candidates could upload a resume, practise a personalized interview, submit responses, and receive an AI-generated assessment.

---

# Milestone 3 — Speech Analysis & AI Monitoring

<badge color="success">Implemented and integration-tested</badge>

## Objective

Milestone 3 extends the Milestone 2 interview workflow by analysing not only **what a candidate answers**, but also selected indicators of **how the candidate communicates**.

It adds speech-to-text processing, filler-word and speaking-pace analysis, webcam-based visual observations, consent and revocation controls, and a transparent four-pillar scoring engine. The resulting information is integrated into the candidate assessment report and recruiter candidate view.

## Major Features Implemented

### 1. Speech-to-text and communication analysis

- Captures audio separately for each interview question using the browser's `MediaRecorder` API.
- Uploads the recorded audio to the FastAPI backend for validation and transcription through the Gemini service.
- Detects filler words such as “uh” and “um”, with contextual handling for legitimate uses of words such as “like”.
- Calculates speaking pace in words per minute when the recording duration is sufficient.
- Generates communication observations using the AI service, with a deterministic fallback when AI analysis is unavailable.
- Reports pronunciation analysis as unavailable rather than inventing phoneme-level measurements that the implementation does not provide.

### 2. Webcam-based visual presentation observations

- Samples webcam frames at a controlled three-second interval after the candidate grants monitoring consent.
- Uses MediaPipe Face Landmarker and OpenCV for face and frame analysis.
- Checks face visibility, multiple faces, camera obstruction, poor lighting, and valid observation frames.
- Estimates eye-contact/gaze alignment using facial landmarks and head-pose-tolerant geometry.
- Reports observable facial-presentation categories, such as attentive/neutral, smiling/engaged, focused brow movement, active speaking, and looking away.
- Uses an unavailable/degraded state when there are insufficient valid observations or when the fallback engine cannot support a metric.

**Interpretation and fairness note:** These are limited visual observations, not reliable measurements of a person's internal emotional state. The platform does not infer honesty, personality, or psychological condition from facial appearance.

### 3. Explicit consent, written-only mode, and revocation

- Before audio/video monitoring, the candidate is shown an explicit consent choice.
- Candidates can continue in written-only mode without granting microphone or camera access.
- Candidates can revoke monitoring consent during an interview.
- Revocation stops active recording, webcam sampling, pending media uploads, and media tracks.
- Written responses remain available and usable if monitoring is declined or revoked.
- Completed sessions reject further monitoring uploads.

### 4. Separate typed answers and spoken transcripts

- Manually typed answers and audio transcripts are stored as separate response fields.
- Each transcript is associated with its corresponding interview question.
- Transcription never overwrites the candidate's typed answer.
- The assessment report displays typed and spoken responses separately.
- The scoring workflow avoids evaluating the same response twice simply because it exists in both forms.

### 5. Four-pillar weighted scoring engine

The Milestone 3 scoring engine retains the Milestone 2 question-level evaluation and introduces the project's four-pillar weighted assessment.

| Assessment pillar | Nominal weight | Assessment focus |
|---|---:|---|
| Communication | **30%** | Clarity, speaking pace, filler-word indicators, and communication quality |
| Confidence | **25%** | Available observable delivery and visual-presentation indicators |
| Technical Relevance | **30%** | Technical correctness, relevance, depth, and problem-solving in interview answers |
| Professionalism | **15%** | Professional communication and response organization |
| **Total** | **100%** | |

The scoring engine follows these rules:

- Unavailable measurements are represented as unavailable, not silently assigned a score of zero.
- If a pillar is unavailable, the report identifies the assessment as incomplete.
- The report discloses nominal weights, effective weights, available-weight coverage, and the calculation method.
- Complete and incomplete assessments are visually distinguishable.
- The existing rubric is retained:
  - 90–100: Excellent
  - 75–89: Good
  - 60–74: Average
  - 40–59: Needs Improvement
  - Below 40: Poor

**Example:** If Confidence (25%) is unavailable, the available nominal weight is 75%. The remaining weights are renormalized to Communication 40%, Technical Relevance 40%, and Professionalism 20%. The report discloses 75% coverage and identifies the result as an incomplete assessment.

### 6. Candidate assessment report

The report now brings together the Milestone 2 evaluation and Milestone 3 monitoring metrics:

- Overall score, rating label, and assessment-completeness status.
- Four-pillar scores with nominal and effective weights.
- Available-weight coverage and calculation-method disclosure.
- Speech pace, filler count/rate, filler breakdown, and communication observations.
- Face visibility, estimated eye-contact alignment, valid-frame counts, and observable presentation categories.
- Explicit unavailable states for unsupported or insufficiently measured metrics.
- Question-by-question scores, strengths, improvement suggestions, and benchmark answers.
- Separate typed-answer and spoken-transcript previews.
- Print-friendly report and text-summary export.
- Personalized preparation topics and actionable next steps.

### 7. Recruiter candidate assessment view

The recruiter candidate-inspection view surfaces the relevant assessment information under the existing recruiter role permissions:

- Four-pillar scores and assessment completeness.
- Speech and visual observation summaries.
- Typed and spoken response previews.
- Unavailable states and technical-observation disclaimer.

Recruiters are not given access to raw audio recordings or webcam frames through this view.

## Milestone 3 Architecture and Technology

| Layer | Technology |
|---|---|
| Frontend | React, Vite, Tailwind CSS |
| Browser audio capture | MediaRecorder API |
| Backend API | Python, FastAPI |
| Database | PostgreSQL 16 |
| Speech transcription and AI analysis | Google Gemini API |
| Computer vision | MediaPipe, OpenCV |
| Persistence and migrations | SQLAlchemy, Alembic |
| Runtime environment | Docker Compose |
| Backend tests | Pytest |
| Frontend tests | Vitest, Testing Library |

### Backend components added or extended

- `backend/app/candidate/speech_service.py` — audio validation, filler detection, speaking pace, and speech metric aggregation.
- `backend/app/candidate/vision_service.py` — frame checks, face observations, gaze/eye-contact estimation, and observable presentation categories.
- `backend/app/candidate/scoring_engine.py` — canonical response construction and four-pillar weighted scoring.
- `backend/app/ai/gemini.py` — asynchronous audio transcription and communication analysis.
- `backend/app/candidate/router.py` and `repository.py` — consent, revocation, audio upload, video-frame analysis, and submission/evaluation integration.
- Alembic migration `d6a9f3e14567` — monitoring consent and metrics persistence fields.

### Main monitoring API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/candidate/interviews/{interview_id}/consent` | Grant or revoke monitoring consent |
| POST | `/api/v1/candidate/interviews/{interview_id}/audio` | Upload and analyse one question's audio |
| POST | `/api/v1/candidate/interviews/{interview_id}/video-frames` | Analyse a sampled webcam frame |
| POST | `/api/v1/candidate/interviews/{interview_id}/submit` | Submit and evaluate the interview |
| POST | `/api/v1/candidate/interviews/{interview_id}/evaluate` | Trigger or retry evaluation |

---

## Milestone 3 — Application Screenshots

The following screenshots are stored in this repository and render directly in GitHub. A mentor can review the implemented output without starting the frontend or backend locally.

### 1. Overall interview assessment

Shows the completed assessment, overall rating, assessment summary, and four-pillar weighted scores.

![SmartHire AI overall assessment and four-pillar scores](/Users/harshini/Projects/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/images/m31.jpeg)

### 2. Speech and visual-presentation insights

Shows speaking pace, filler-word count/rate, pronunciation availability, face visibility, estimated eye-contact alignment, valid observation frames, and observable presentation categories.

![SmartHire AI speech and visual presentation insights](/Users/harshini/Projects/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/images/m32.jpeg)

### 3. Question-by-question assessment

Shows an individual question, its score, the candidate's spoken transcript, strengths, improvement suggestions, and benchmark answer. Typed and spoken responses are displayed separately.

![SmartHire AI question-by-question assessment](/Users/harshini/Projects/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/images/m33.jpeg)

### 4. Personalized preparation roadmap

Shows recommended study topics and actionable next steps derived from the assessment.

![SmartHire AI personalized preparation roadmap](/Users/harshini/Projects/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/images/m34.jpeg)

---

## Milestone 3 Verification Results

The implementation and verification report recorded these results after the final integration changes:

| Verification | Reported result |
|---|---:|
| Full backend test suite | **321 passed** |
| Full frontend test suite | **14 passed** |
| Frontend production build | **Passed** — 1,659 modules transformed |
| Docker API | Rebuilt; container reported healthy |
| PostgreSQL | PostgreSQL 16 container reported healthy |
| Alembic migration | `d6a9f3e14567` reported as head |
| MediaPipe runtime | `FaceLandmarker` initialization verified inside the API container |
| Live browser integration | Headless Chrome exercised consent, capture/upload transport, revocation, submission, and report persistence |
| Raw media retention audit | No raw audio or webcam frames found in the audited upload directory |

### Validation boundaries

The live browser integration used Chromium's synthetic media devices. This verified browser capture, encoding, API transport, revocation, and persistence paths, but synthetic media does **not** establish natural-English transcription quality or successful face/eye-contact detection on a real person. Those should be manually validated using a real microphone and webcam.

The recruiter view was covered by frontend tests and API authorization checks; a separate full interactive recruiter browser session was not part of the reported live run.

---

## Milestone 4 — Next Focus

Milestone 4 will build on the completed interview and assessment workflow, focusing on platform analytics, performance visualizations, reporting/notifications, final testing and validation, and deployment.


