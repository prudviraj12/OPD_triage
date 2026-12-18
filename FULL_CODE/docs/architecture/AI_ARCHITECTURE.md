# Smart intake – AI architecture

Audience: developers and reviewers. This describes how voice, document scanning, extraction,
questions, devices and emergency assistance fit around the existing triage pipeline.

**Core rule:** AI only *proposes* intake values. A nurse accepts, edits or rejects each one.
Only verified values reach the form, and only the saved form reaches the existing safety rules
and model (`ml/inference/predictor.decide`, `backend/app/services/assessments/safety_rules.SafetyRules`). The model, its thresholds and the
safety rules are unchanged.

```
patient arrives
   │
   ├─► Emergency assistance (no form, no AI) ──► emergency_requests ──► nurse board (3 s poll)
   │
   ▼
nurse workspace: Voice │ Scan document │ Manual │ Returning patient
   │          │                │                │
   │   faster-whisper    OpenCV + Tesseract   identity check (ID + DOB)
   │          │                │                │
   │          └──── text ──────┴── structured ──┘
   │                         ▼
   │              shared extraction engine (rules, dictionaries, no generative model)
   │                         ▼
   │        conflict resolution against the current form (never overwrite)
   │                         ▼
   │        Verify panel: Accept / Edit / Reject per field  ──► "Apply verified details"
   ▼                         ▼
 form (+ device readings confirmed by nurse, + answers to follow-up questions)
   ▼
 existing emergency check ─► existing safety rules + H1 model ─► nurse confirms ─► queue
```

## Components

| Layer | Files | Notes |
|---|---|---|
| Speech | `backend/app/services/speech/` | `audio_processor` decodes in memory (PyAV), checks length 0.4–120 s, measures level/SNR/clipping, detects silence. `transcriber` loads faster-whisper once (CUDA int8_float16 → CPU int8 fallback), VAD filter, beam 5, no conditioning on previous text. `language_detector` limits detection to English/Hindi/Telugu and re-runs as Telugu when Telugu speech was written in Devanagari. |
| OCR | `backend/app/services/ocr/` | `image_processor`: size limits, resize, blur score, orientation (Tesseract OSD), denoise, CLAHE contrast, deskew, adaptive threshold. `text_extractor`: Tesseract LSTM with word confidences; words < 60 % marked uncertain, lines < 40 % unreadable. `document_reader`: JPG/PNG/PDF (≤ 5 pages, ≤ 10 MB); PDF text layer used directly when present. |
| Extraction | `backend/app/services/intake/` | `entity_extractor` splits clauses, finds demographics, conditions, medicines (dose, unknown names flagged with closest known name), allergies, history, duration, severity, vitals, symptoms (existing `services/assessments/language.lexicon_extract`). Handles negation ("no", "denies", "नहीं", "లేదు"), family history, past history, and current vs earlier readings. Spoken numbers in Hindi/Telugu are converted and flagged for review. |
| Mapping & conflicts | `field_mapper.py`, `conflict_resolver.py` | Builds one row per form field with evidence and sources. Status: *new*, *matches*, *addition* (list fields), *conflict* (different value, nurse-verified field, or sources disagree – nurse must choose). Historical vitals (all OCR vitals, any "was/last week/at home" reading) are listed separately and never offered for the form. Core fields not found are listed as "not mentioned – never assumed normal". |
| Questions | `question_engine.py`, `question_templates.json` | Fixed, documented templates in English/Hindi/Telugu. Conditions only on what is already known (age < 2 → months; complaint → duration/severity; not male and 12–55 → pregnancy; no vitals → measure). The emergency check runs first and is returned with every question set. |
| Identity | `services/patients/identity.py`, `api/routes/returning.py` | Verify = patient ID + date of birth (or normalised full name when no DOB is on record). Issues a signed 15-minute token bound to patient and nurse. History summary requires the token and excludes previous vitals, symptoms and priorities. |
| Emergency | `services/emergency/`, `api/routes/emergency.py` | Requests are stored before anything else. One open request per patient session (`open_key` unique index); retries with the same `request_key` return the same request; repeated presses increment a counter. `first_seen_at` is set when a nurse screen confirms receipt after rendering or a nurse acknowledges the request, and the patient screen says "received" only after that. Completing the intake creates an "Unidentified EMR-…" patient that can later be reconciled with a verified existing patient. |
| Devices | `services/devices/` | Common reading format (device ID, type, value, unit, measured time). Unit normalisation (°F→°C, kPa→mmHg), possible-range checks, time window checks, freshness (≤ 10 min). Readings stay *pending* until a nurse confirms. The only implemented device is the **synthetic simulator** (`SIM-…` IDs, flagged `synthetic`); no real hardware has been connected or tested. |
| Runtime | `core/ai_runtime.py` | One dedicated worker thread for heavy inference, at most 3 waiting requests (then HTTP 503 "busy"); emergency and manual endpoints never wait for it. Upload size checked before reading. CUDA DLLs from the pip wheels are registered at start-up. |

## API

| Method & path | Role | Purpose |
|---|---|---|
| `GET /api/intake/capabilities` | nurse | Which AI options are available and why not |
| `POST /api/intake/extract` | nurse | Extract from text / structured history; returns rows + emergency preview |
| `POST /api/intake/questions` | nurse | Next relevant questions + emergency preview |
| `POST /api/voice/transcribe` | nurse | Audio (+ consent, language, current form) → transcript + analysis |
| `POST /api/check-in/voice` | patient session | Audio → transcript only (rate-limited) |
| `POST /api/ocr/scan` | nurse | Document (+ consent, language, current form) → text, warnings, analysis |
| `POST /api/patients/{code}/verify` | nurse | Identity check → short-lived token |
| `POST /api/patients/{code}/summary` | nurse + token | Historical conditions, medicines, allergies, history, demographics |
| `PATCH /api/patients/{code}/demographics` | nurse + token | Add a verified date of birth |
| `POST /api/emergency/requests` | nurse | Raise emergency (idempotent by `request_key`) |
| `GET /api/emergency/requests` | nurse, observer | Read-only board feed |
| `POST /api/emergency/requests/{reference}/received` | nurse | Idempotent delivery receipt after rendering. Clinical acknowledgement is separate. |
| `POST /api/emergency/requests/{ref}/acknowledge` · `/resolve` · `/register` · `/reconcile` | nurse | Workflow |
| `POST /api/check-in/emergency`, `GET /api/check-in/emergency` | patient session | "I need help now" and its delivery status |
| `GET /api/devices/types`, `GET/POST /api/devices/readings`, `POST /api/devices/simulate`, `POST /api/devices/readings/{id}/review` | nurse | Device readings |

Management users have no access to any of these. Observers can see the emergency board but not
act on it.

## Data and privacy

* **Not stored:** audio, images, PDFs, transcripts, OCR text. Uploads are processed in memory;
  PyMuPDF and OpenCV work on byte buffers, so there are no temporary files to clean up.
* **Stored:** the verified intake (as before); per field *which source* supplied it and whether
  the nurse accepted, edited or typed it (`intake_field_sources` – field name, source, status,
  confidence, no values); emergency requests (conditions, optional location, timestamps, who
  acknowledged); device readings (numbers and device IDs only).
* **Audit log:** event names, counts, sources, languages, latencies – never transcripts, document
  text, names or dates of birth.
* **Consent:** voice and document endpoints reject requests without the consent flag; the UI
  requires the nurse (or patient) to tick consent first.
* **Patient isolation:** the patient portal can only see its own request, identified by a hash of
  its signed session cookie; patient voice returns only the transcript (no extraction, no history).
* **Limits:** audio ≤ 8 MB and ≤ 120 s; documents ≤ 10 MB, ≤ 5 pages, ≤ 40 megapixels;
  file signatures checked, not just extensions; patient voice is limited per session (12/hour)
  and patient help requests per IP address (5 per 10 minutes, repeat presses are not refused).

## Database migration `0004_smart_intake`

Adds `patients.date_of_birth`, `patients.identity_status`, `patients.merged_into_id` (FK on
PostgreSQL), and tables `emergency_requests`, `intake_field_sources`, `device_readings`.
Reversible with `alembic downgrade 0003`. Tested on SQLite and on a disposable PostgreSQL 18
cluster (upgrade → `alembic check` → downgrade → upgrade).

## What is *not* AI here

The emergency workflow, the questions engine, identity verification, device validation and all
safety rules are deterministic code. The only learned models added are Whisper (speech) and
Tesseract's LSTM (text recognition). There is no generative language model; the extraction engine
cannot invent values that are not in the source text, and it never infers vital signs.
