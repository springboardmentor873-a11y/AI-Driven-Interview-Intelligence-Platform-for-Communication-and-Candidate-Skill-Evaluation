# Gemini setup

All AI requests now go through the backend to Google Gemini. There is no OpenAI fallback.

In `backend/.env`, set:

```dotenv
GEMINI_API_KEY=your_key
GEMINI_MODEL=gemini-4-hydrogen
GEMINI_TRANSCRIPTION_MODEL=gemini-2.5-flash
```

Keep the existing Supabase settings. Never put a Gemini or service-role key in a `VITE_` variable. Old `OPENAI_` entries are ignored and can be removed. Restart the backend after editing the file.

Questions, saved-answer feedback and recording transcription share the Gemini integration. Existing saved reports remain readable and retain their original model attribution. Legacy platform model settings resolve to GEMINI_MODEL automatically; migration 006 optionally persists the change. Administrator model edits must begin with `gemini-`. The AI pause switch remains enforced.

Transcription supports audio/video WebM and MP4 from the recorder. Inline requests are capped at 14 MB before base64 encoding; the recorder stops new recordings at 12 MB or two minutes. Older larger files can remain stored but must be re-recorded shorter for transcription. Review transcripts before inserting them. Text feedback does not measure emotions, confidence, pronunciation or camera attention.

Local checks: `npm.cmd run build`, `npm.cmd test`, and, from backend, `.venv/Scripts/python.exe -m pytest -q`.

Live acceptance: sign in as candidate, generate and save an interview, save answers, record/save/transcribe speech, finish the session, generate feedback, reload the report and inspect progress. Verify assigned evaluator access with another account. API credentials, model access and sufficient project quota are required; local mocked tests do not establish live success.

Resume skill extraction remains local PDF extraction. Email reminder delivery and biometric analysis are not implemented by switching providers.

Provider references: https://ai.google.dev/gemini-api/docs/structured-output and https://ai.google.dev/gemini-api/docs/audio

Transcription uses its own backend model setting; the administrator AI pause switch applies to both models. Live synthetic checks passed for five questions, structured feedback, and WAV speech transcription. Full signed-in recording/storage/report workflows still need browser acceptance testing.
