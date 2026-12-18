# Smart intake implementation progress (resume record)

Branch: `main` (working tree only — **no commits without owner approval**).
Never work in `OPD_triage_backup`. Never retrain or overwrite `ml/saved_models/h1.joblib`.

## Model integrity baseline (recorded before any change, 2026-12-18)

| File | SHA-256 |
|---|---|
| ml/saved_models/h1.joblib | `afd3e9803936dc801c8febfa0e6d2ad0e7bc7288eb01c8ac82187be7022933bf` |
| ml/saved_models/h1-incumbent-afd3e9803936.joblib | `afd3e9803936dc801c8febfa0e6d2ad0e7bc7288eb01c8ac82187be7022933bf` |
| ml/saved_models/models.joblib | `0092ed7627e4c54f7b48b72b550fa6d7ca50452168bbac8f32c287184fef395d` |
| ml/saved_models/controlled/B.joblib | `56934d83e58a65e6964caf726cafde7855cdc5d11dadef3b0d143be43fde1237` |
| ml/saved_models/controlled/C.joblib | `de81d68c433b61ee146328b484929320827688dfbf56a28d7acec6935ff871d1` |
| ml/saved_models/hybrid/heads27.joblib | `731a4b4a947ee399d32b54bd663b637b3ec3af9380f634a1aff5cd77491afb88` |

## Owner decisions (2026-12-18)

- Speech: cached `faster-whisper-large-v3-turbo`, CUDA (int8_float16) with automatic CPU int8 fallback.
- OCR: Tesseract 5.4 (UB-Mannheim, winget) + OpenCV + PyMuPDF. Hindi/Telugu `tessdata_fast` files in `.opd/tessdata` (git-ignored).
- Git: stay on `main`, no commits.
- Identity verification: add optional `patients.date_of_birth` (reversible migration 0004); verification = ID + DOB, name match when DOB was never recorded.

## Environment found

Python 3.12.0 venv `..\.venv`; torch 2.8.0+cpu (left untouched); RTX 3050 6 GB, driver 581.86; ffmpeg on PATH; Tesseract absent before this work.

## Phase log

| Phase | State | Notes |
|---|---|---|
| 1 Inspect + protect model | done | Hashes above. Reuse: `lexicon_extract`, `SafetyRules.check`, `EmergencyAlert`, `creation_key`, `?patient=` autofill. |
| 2 Emergency quick registration | backend done + tested | `routes/emergency.py` (staff `/api/emergency/*`, patient `/api/check-in/emergency` — patient cookie is path-scoped to /api/check-in). Separate `emergency_requests` table: no fabricated age (Intake.age is NOT NULL and age 0 would trigger infant rules). Delivery = first nurse fetch (`first_seen_at`). |
| 3 Voice | backend done + tested | faster-whisper 1.2.1; PyAV 19 broke `decode_audio(metadata_errors)` → own in-memory PyAV decode. Telugu auto-detect fails (Whisper guesses hi/ta) → Devanagari-Telugu re-detection + UI recommends selecting Telugu. CUDA via pip nvidia wheels + `os.add_dll_directory`. |
| 4 Extraction + autofill | backend done + tested | `services/intake/*`. Clause context: negation/family/past/reported. Number words hi/te. Conflicts never overwrite. |
| 5 OCR | backend done + tested | Tesseract 5.4 + `.opd/tessdata` (eng,hin,tel,osd) via TESSDATA_PREFIX. In-memory only. |
| 6 Returning patient | backend done + tested | `routes/returning.py`: verify (DOB, name fallback) → 15-min token bound to patient+nurse → summary excludes vitals/symptoms/priorities. |
| 7 Follow-up questions | backend done + tested | `question_templates.json` + `question_engine.py`. |
| 8 Devices | backend done + tested | `services/devices/*`, synthetic simulator (SIM- ids reserved), 10-min freshness. |
| 9 UI | done + tested | `features/*`, `hooks/*`, `services/*Api.ts`; `pages/Intake.tsx` (5 options, verify→apply, emergency mode `?emergency=REF`, returning history only after verification, questions aside, device readings, provenance on submit, DOB); `Shell.tsx` (Emergency button + board); `Patient.tsx` (I need help now, voice complaint, DOB); `features/features.css`. Voice/OCR uploads send the form snapshot so proposals become conflicts, never overwrites. OCR-proposed name/DOB apply only to new registrations. |
| 10 Tests, benchmarks, docs | done | 6 new Playwright tests (real OCR + real Whisper via Chrome fake mic, mic denial); 12 vitest; backend suite incl. real_ai. Postgres: migration 0004 upgrade → `alembic check` → downgrade → upgrade on a disposable PG 18 cluster (scratchpad, port 55439, deleted) — live DB untouched (app role lacks CREATEDB). `scripts/benchmark_intake.py` → `.opd/benchmarks/intake*.json`; first run exposed 2 extraction gaps ("BP now 128/82", "She is 62") → fixed + unit tests. Docs in `docs/`. `requirements-intake.txt`, `setup_intake.bat`, `scripts/setup_intake.py`. `python-multipart` added to `requirements.txt` (FastAPI needs it for Form/File routes). Model hashes re-verified identical. |

## Notes for whoever continues
- Most new files appeared **staged** in the git index during the session; this agent never ran `git add` or `git commit`. Review before committing.
- All code is AI-generated: human review, approval and security testing are required before merging.

## Dependencies installed (venv)
faster-whisper 1.2.1, ctranslate2 4.9.4, av 19.1.0, nvidia-cublas-cu12 12.9.2.10, nvidia-cudnn-cu12 9.29.0.40, nvidia-cuda-nvrtc-cu12, onnxruntime 1.32.0 (faster-whisper VAD), opencv-python-headless 5.1.0.95, pymupdf 2.3, pytesseract 0.3.13, python-multipart 0.0.36, psutil 7.2.2. numpy 2.2.6 and torch 2.8.0+cpu unchanged.
System: Tesseract 5.4.0.20240606 (winget UB-Mannheim.TesseractOCR).
Test fixtures: `tests/fixtures/audio/*.webm` (English via offline SAPI; hi/te/mixed via edge-tts, installed only in a scratch folder), documents rendered at test time.
