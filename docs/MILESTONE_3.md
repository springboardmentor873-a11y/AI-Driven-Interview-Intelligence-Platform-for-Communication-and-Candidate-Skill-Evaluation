# Speech and camera practice

Apply migration 007 once. Start a new candidate interview. In Practice out loud, consent to recording and optionally enable live English captions and local camera monitoring. Start recording, speak, stop, review the transcript, and insert it as your answer. Save observations, then save the answer before moving on. Observations are bound to the exact answer text; edits require saving observations again. Finish all five answers and generate a new report.

Live captions use the browser SpeechRecognition service, which may transmit audio to the browser vendor. Support and network availability vary; unsupported browsers show an explicit Gemini-after-recording fallback. Current recognition language is English (India). Gemini transcription is separately requested after saving a recording. Review both for transcription errors.

Microphone energy is sampled every 100 ms. Pauses are low-energy gaps of at least 1.2 seconds between voiced segments; starting/ending silence is excluded. Noise, quiet voices and device processing can affect this heuristic. Pace is transcript words divided by total recording duration. Fillers are counted in the transcript, so recognition omissions affect counts.

MediaPipe camera inference runs locally at approximately 1.4 samples/second and pauses when the document is hidden. Assets are served from public/mediapipe, loaded only on opt-in. We retain no raw face landmarks. A single visible face and approximately forward head direction are summarized. Direction compares relative nose/eye landmark positions, not calibrated eye gaze. Camera images may still be stored if the user explicitly saves their video recording. Camera monitoring measures neither confidence nor emotion and is excluded from scoring.

Reports use relevance 40%, communication 40%, and organization 20%. With usable speech data, communication is 80% text clarity/grammar and 20% fluency. Fluency equally weights filler frequency (100 minus 1000 times filler/word ratio, clamped to zero) and pace (100 within 100–180 words/minute, minus 1.5 per word/minute outside, clamped to zero). Without usable speech data, communication remains text-only. Pauses are descriptive and have no penalty. This is an explicit practice heuristic, not a validated employment assessment. Client observations are unverified and never used for access decisions.

Each report includes score explanations and grammar, completeness and a practice exercise for every answer. Existing reports remain unchanged. A new session is needed to demonstrate the new report format.

Validation still requiring a human: microphone permission, spoken-caption accuracy, camera/no-face/turned-head behavior, low-light performance, mobile support and end-to-end saved observations. No camera or microphone permission is granted automatically by the app. Permission rejection must leave typed answers usable.

Model asset source: https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task
Runtime package: @mediapipe/tasks-vision (locked in package-lock.json).
