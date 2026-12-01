# 5. AI engine (Milestone 2)

Two modes, same API and same output shape.

| | Rule-based (default) | OpenAI (optional) |
|---|---|---|
| Turn on | nothing to do | put `OPENAI_API_KEY` in `backend/.env` (model: `OPENAI_MODEL`) |
| Needs internet | no | yes |
| Resume analysis | ~100-skill dictionary with word-boundary matching (so "JavaScript" never counts as Java and "PostgreSQL" never counts as SQL), section detection, date-range maths for experience, degree / institution / CGPA patterns | LLM refines summary, projects, experience and education; the rule-based result is the fallback |
| Questions | Question bank (16 skill banks, HR, behavioral, aptitude, CS fundamentals) x 3 difficulty tiers, personalised by resume skills, projects and domain | LLM writes questions from skills, projects, level, type, difficulty |
| On failure | n/a | silently falls back to rule-based |

Code: `backend/app/services/` (`resume_parser.py`, `question_generator.py`, `llm.py`).

How question selection works (rule-based)
1. Pick skill banks: domain banks first, then banks matching the resume skills (only resume skills for the "general" domain).
2. Pull the chosen difficulty first, then the nearest tiers, round-robin across skills so one skill doesn't dominate.
3. Technical interviews start with "Walk me through your project ..." when a project is found.
4. Pad with CS-fundamentals questions so every type / difficulty can return up to 15 questions.

Safety: resume text is treated as untrusted data in LLM prompts, and LLM output is validated and length-limited before it is stored.

Limits
- Scanned (image-only) PDFs have no text; the API returns a clear error. OCR can be added later.
- Detected skills depend on the dictionary; a new skill is one line in `SKILLS`.
