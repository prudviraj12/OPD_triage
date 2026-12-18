# Smart intake

Audience: hackathon judges, nurses trying the prototype, and developers. Research prototype with
fictional data – **not clinically validated and not for clinical use.**

Smart intake adds faster ways to fill the existing OPD intake form – speaking, scanning a document,
reusing a verified returning patient's history, confirmed device readings and short follow-up
questions – plus an emergency button that works without any form. The nurse verifies every value.
The existing safety rules and the finalized H1 model are unchanged and still make the assessment
from the saved form.

See also: [INSTALLATION.md](../operations/INSTALLATION.md) · [AI_ARCHITECTURE.md](../architecture/AI_ARCHITECTURE.md) ·
[VOICE_RECOGNITION.md](VOICE_RECOGNITION.md) · [OCR_PIPELINE.md](OCR_PIPELINE.md) · [DEMO_GUIDE.md](../operations/DEMO_GUIDE.md)

## Workflow

1. **Emergency check first.** A red **Emergency** button is in the nurse header and on the intake
   screen; patients have **I need help now** on the check-in screen. Neither needs a name, ID,
   documents, voice or any model.
2. **Choose an intake option:** Voice intake · Scan document · Manual entry · Returning patient ·
   Emergency assistance.
3. **Review.** Every proposed value is shown with its source text, its source (voice, document,
   previous visit, device, question) and a status: *new*, *matches*, *adds items* or *conflict*.
   Nothing is pre-selected. The nurse accepts, edits or rejects each item.
4. **Apply verified details.** Only accepted or edited values go into the form. A value already in
   the form is never replaced without the nurse choosing it.
5. **Next questions** (side panel) ask only what is still missing; the live emergency check runs
   throughout.
6. **Save.** The usual emergency check, safety rules and H1 model run; the nurse confirms the
   recommendation; the patient joins the queue. The saved intake records which source supplied each
   field and whether the nurse accepted, edited or typed it.

## Features

| Feature | What it does | Safeguards |
|---|---|---|
| Voice intake (nurse) | Record up to 90 s; English, Telugu, Hindi or automatic detection; live level meter and timer; stop, cancel, retry; editable transcript; extraction from the corrected transcript | Consent tick required; audio processed in memory and not stored; silence, noise and clipping warnings; low-confidence parts listed; Telugu is re-checked when it was transcribed in Hindi script |
| Voice (patient check-in) | "Speak instead of typing" for the complaint | Transcript only, shown for correction; no extraction or history; 12 recordings per hour per session |
| Scan document | Camera or JPG/PNG/PDF (≤ 10 MB, ≤ 5 pages); English, English+Hindi, English+Telugu; original shown beside recognised text | Consent required; uncertain words highlighted, unreadable lines marked; blur and handwriting warnings; all vitals on a document are historical and never applied; unknown medicine names flagged with the closest known name to confirm |
| Shared extraction | Age, sex, pregnancy, complaint, duration, severity, conditions, medicines with dose, allergies, history, vitals, symptoms | Negation ("no chest pain", "नहीं", "లేదు"), family history, past history and earlier readings separated; never infers vitals or sex; missing items listed as "not mentioned – never assumed normal"; spoken Hindi/Telugu numbers flagged for review |
| Returning patient | Search, verify identity (ID + date of birth; full name if no DOB on record), then see dated previous conditions, medicines, allergies, history | Names hidden until verified; token valid 15 min for that nurse and patient; previous vitals, symptoms and priorities are never reused; each history item still needs acceptance |
| Follow-up questions | One question at a time from approved templates in English, Hindi, Telugu; tap answers, scale, durations, voice answers; "None" / "Unable to answer"; progress bar | Skips answered and irrelevant questions (e.g. pregnancy only when not male and age 12–55); emergency warning returned with every question set |
| Device readings | BP, pulse oximeter, thermometer, heart rate through one validated interface | Unit normalisation, possible-range and time checks, stale readings disabled; nurse must confirm; **only a labelled synthetic simulator exists – no physical device has been tested** |
| Emergency assistance | Nurse: one click with optional conditions and location → board alert on every nurse screen (3 s refresh) → acknowledge → complete intake as "Unidentified EMR-…" → reconcile with a verified patient later. Patient: one button, status shows *saved*, then *received by nurses* only after a nurse screen loaded it, then *a nurse is coming* | Request stored before anything else; duplicates prevented (one open request per patient session, idempotent nurse retries, repeat presses counted); if saving fails the screen says the request was **not** recorded and to call for help; not a triage decision |

## Measured performance

Measured on the development laptop (Windows 11, Intel Core i5-12450HX, 16 GB RAM, NVIDIA RTX 3050 6 GB), synthetic data,
`scripts/evaluation/benchmark_intake.py`, 3 repeats, warm models. Numbers are machine time only.

| Measure | Result |
|---|---|
| Speech model load (GPU, int8_float16) | 4.4 s (once, at start-up) |
| Transcription, English 9.9 s clip | 0.53 s median (0.05× real time) |
| Transcription, Hindi 9.3 s clip | 0.71 s |
| Transcription, Telugu 6.6 s clip (Telugu selected) | 0.90 s |
| Transcription, Hindi–English mix 6.4 s clip | 0.92 s |
| Extraction after transcription | 5 ms median (2–26 ms) |
| OCR, printed prescription image | 0.95 s; mean word confidence 0.89 |
| OCR, skewed photo / upside-down image | 0.96 s / 0.99 s (both corrected) |
| OCR, scanned 1-page PDF / PDF with text layer | 1.15 s / 0.01 s |
| OCR, blurred image | 0.45 s, correctly reported as unreadable |
| Emergency request → visible in nurse feed (API) | 15 ms median; the browser board polls every 3 s |
| Process memory (RSS): API + OCR / + speech model loaded / peak during transcription | 287 MB / 404 MB / 907 MB (plus GPU memory) |

**CPU only** (`--cpu`, int8, 2 repeats): model load 7.1 s; transcription 7.5 s (English 9.9 s clip),
8.2 s (Hindi 9.3 s), 10.6 s (Telugu 6.6 s), 14.9 s (mixed 6.4 s); process memory 1.2 GB. Voice
intake works without a GPU but is 11–16× slower than on this GPU.
Results: `..\.opd\benchmarks\intake.json` and `intake-cpu.json`.

**Extraction check:** on 12 author-written synthetic statements (24 expected fields, 5 traps such as
denied conditions and earlier readings), the first run found 21 of 25 expected fields with no wrong
values; it missed "BP now 128/82" and "She is 62". Both were fixed and are now covered by unit tests;
the second run found 24 of 24 (the sex label inferred from "she" was removed on purpose – sex is not
inferred from pronouns). Because the same statements were used to fix the engine, this is not an
independent accuracy estimate.

**Not measured:** real-world transcription accuracy, correction rates by nurses, total human intake
time, and manual vs assisted time. These need a supervised usability study with staff. The design
target of a 60-second intake is therefore unverified.

## Known limitations

* Automatic language detection often labels Telugu speech as Hindi; selecting Telugu works much
  better. Spoken numbers can be mis-heard (e.g. "साट" for "साठ") – they are flagged for review.
* OCR is for printed text. Handwriting is detected as low confidence and must be typed.
* Medicine and condition dictionaries are limited; unknown names are flagged, not corrected.
* Identity verification without a recorded date of birth falls back to a full-name match and is
  shown as weaker; add the date of birth after checking a document.
* Emergency delivery to nurse screens uses 3-second polling, not push; a nurse screen must be open.
  The patient screen says "received" only after that happens.
* Rate limits are kept in memory per API process.
* Device readings are not bound to a specific patient until the nurse confirms them into a form,
  and only a synthetic simulator exists.
* Microphone and camera need localhost or HTTPS.
