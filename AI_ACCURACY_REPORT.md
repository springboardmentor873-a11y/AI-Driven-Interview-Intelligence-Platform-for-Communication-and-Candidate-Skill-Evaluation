# SmartHire AI — AI Accuracy & Validation Report

**Environment:** 16 GB RAM Windows CPU-only laptop (no NVIDIA GPU), Python 3.12 (`run_benchmarks.py`).  
**Honesty & Scope Note:** All metrics below are **actual measured outputs** from `backend/benchmarks/run_benchmarks.py` and prior Docker live-AI benchmarks (`TESTING.md`). Synthetic benchmarks are explicitly labeled as synthetic; observable webcam indicators (`vision.py`) are practice observations only and never measures of emotion, competence, or hiring suitability.

---

## 1. Resume Extraction Benchmark (`bench_resumes`)
- **Dataset:** 3 unseen synthetic resumes (Backend Engineer, Data Scientist, Fresh Graduate).
- **Skill Extraction:** Precision `1.000`, Recall `1.000`, F1 `1.000` (`TP=20, FP=0, FN=0`).
- **Section Recall (`education`, `experience`, `projects`):** `1.000` (`100%`).
- **Prior 5-Resume + OCR Benchmark (Docker + Tesseract + `qwen2.5:1.5b`):** `45/45` deterministic fields (`100%`), Tesseract OCR extracted `188` chars from scanned image-only PDF (`SCANNED_RAW_LEN=0`), `3/3` live LLM insights (`0%` hallucination).

## 2. Grammar & Expression Detection (`bench_grammar`)
- **Dataset:** 12 independent sentences covering all 7 categories (Subject-Verb Agreement, Incorrect Tense Usage, Article/Preposition, Sentence Structure, Incorrect Word Usage, Repetitive Expressions, Sentence Fragments) + 3 clean control sentences.
- **Measured Results:** Precision `1.000`, Recall `1.000`, F1 `1.000` (`TP=9, FP=0, FN=0, TN=3`), Category Match Rate `1.000`.
- **Fallback Behavior:** Uses self-hosted LanguageTool HTTP (`LANGUATOOL_URL`) when available; falls back transparently to `grammar_engine.py` (`structural_nlp`) without Java overhead.

## 3. Pronunciation & Articulation Assessment (`bench_pronunciation`)
- **Typed / Short Audio (`< 4` words or `< 2.0s`):** Correctly returns `status: "unmeasured"`, `pronunciation_score: null`.
- **Spontaneous Interview Mode:** Returns `whisper_word_acoustic` score (`phoneme_alignment_available: false` honestly reported unless `PRONUNCIATION_PROVIDER=wav2vec2` + `torch`/`transformers` actually execute), flags low-clarity content words (`postgresql` at `0.51` probability), and keeps `asr_confidence` separate from pronunciation score.
- **Reference-Text Exercise Mode:** Uses `reference_word_alignment` via sequence alignment without penalizing consistent accents in spontaneous speech.

## 4. Question Generation, Evaluation & Consistency (`bench_questions_and_evaluation`)
- **Local Deterministic Mode (`llm_available: false`):**
  - `strong`: `87.6` (repeat diff `0.0`)
  - `average`: `65.9` (repeat diff `0.0`)
  - `weak`: `50.0` (repeat diff `0.0`)
  - `irrelevant`: `55.3` (repeat diff `0.0`)
  - **Observed Limitation:** Without Ollama running, `irrelevant` still receives completeness/grammar credit (`55.3`), whereas `keyword_relevance` drops to `0.0`. Enabling Ollama (`qwen2.5:1.5b` / `qwen2.5:7b`) provides semantic irrelevance detection (`0/8` fallbacks, MAE `10.74`, avg latency `28.92s` in live Docker benchmark).

## 5. Remaining Limitations & Recommendations
1. **Phoneme-Level Wav2Vec2 GOP:** Implemented behind `PRONUNCIATION_PROVIDER=wav2vec2`; requires `torch` + `transformers` (~1.2 GB RAM), disabled by default on the 16 GB CPU laptop.
2. **LanguageTool HTTP:** Optional `erikvl87/languagetool` Docker profile (`--profile languagetool`, 256–512 MB JVM); otherwise uses zero-Java `structural_nlp`.
3. **Speech WER (Prior Docker Benchmark):** Faster-Whisper `tiny` `int8` achieved WER `0.118` (clean 6.68s WAV, `12.49s` cold) and `0.0` (filler WAV, `1.32s` warm).

## 6. Observable Vision Signals (`bench_vision` in Docker `api` Container)
- **Dark Frame:** `status: "poor_lighting"`, `face_present: false`, `head_orientation: "unavailable"`, `confidence: 0.15`, with explicit `limitations` disclaimer.
- **Bright Uniform Frame (No Face):** `status: "no_face"`, `face_present: false`.
