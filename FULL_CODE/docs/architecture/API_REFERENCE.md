# API reference

Audience: developers. All paths are under `/api`, served by FastAPI on `127.0.0.1:8000` (set
`OPD_API_PORT` to change it) and proxied by Vite from the frontend port. The live, generated schema
is at `http://127.0.0.1:8000/docs` while the server runs.

This table was produced by listing the routes the app factory registers (`backend/app/main.py`).
"Access" names the dependency in `backend/app/api/dependencies.py`:

- **public**: no sign-in
- **patient session**: signed check-in cookie from `POST /api/check-in/session`
- **staff**: any active `nurse`, `observer` or `management` account
- **clinical**: `nurse` or `observer`
- **nurse**: `nurse` only

## Health and authentication (`api/routes/auth.py`, `main.py`)

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/health` | public | Readiness check |
| POST | `/auth/login` | public | Username and password, sets the session cookie |
| GET | `/auth/me` | staff | Current account and role |
| POST | `/auth/logout` | public | Clears the session cookie |

## Patient portal (`api/routes/patient.py`, `emergency.py`, `voice.py`)

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/check-in/session` | public | Opens a signed patient check-in session |
| POST | `/check-in/forget` | public | Clears the receipt on a shared device |
| POST | `/check-in` | patient session | Self check-in |
| GET | `/check-in` | patient session | Own receipt (token, status, nurse-confirmed department) |
| POST | `/check-in/emergency` | patient session | "I need help now" (rate-limited, deduplicated) |
| GET | `/check-in/emergency` | patient session | Delivery status of own help request |
| POST | `/check-in/voice` | patient session | Audio to transcript only (12 per hour per session) |

## Assessment, patients and visits (`api/routes/visits.py`)

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/intake/emergency-check` | clinical | Live emergency rule check for an unsaved form |
| POST | `/intake/h1-assessment` | nurse | One flat official-format intake to an assessment, without registering a patient |
| GET | `/patients` | clinical | Search patients |
| POST | `/patients` | nurse | Register a patient and first visit, then assess |
| GET | `/patients/{code}` | clinical | Patient history |
| POST | `/patients/{code}/visits` | nurse | New visit for a returning patient |
| GET | `/visits/{visit_id}` | clinical | Visit detail with intake revisions, assessments and decisions |
| POST | `/visits/{visit_id}/assess` | nurse | Assess the current intake |
| POST | `/visits/{visit_id}/reassess` | nurse | New intake revision and assessment |
| POST | `/visits/{visit_id}/decision` | nurse | Approve or override, with reason |
| PATCH | `/visits/{visit_id}/status` | nurse | Move to consultation or completed |
| GET | `/visits/{visit_id}/alerts` | clinical | Emergency alerts for a visit |

## Workspace and management (`api/routes/workspace.py`)

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/meta` | clinical | Departments, labels and form metadata |
| GET | `/demo-cases` | clinical | Fictional preset intakes |
| GET | `/queue` | clinical | Queue ordered by confirmed priority, then arrival |
| GET | `/alerts` | clinical | Open emergency alerts |
| POST | `/alerts/{alert_id}/acknowledge` | nurse | Acknowledge an alert |
| GET | `/dashboard` | clinical | Nurse dashboard counts |
| GET | `/analytics?days=1..30` | staff | Aggregate operations (management portal) |
| GET | `/model-evaluation` | staff | Contents of `reports/evaluation/h1_results.json` and `reports/simulation/h1_simulation.json` |

## Emergency requests (`api/routes/emergency.py`)

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/emergency/requests` | nurse | Raise an emergency, idempotent by `request_key` |
| GET | `/emergency/requests` | clinical | Board feed |
| POST | `/emergency/requests/{reference}/received` | nurse | Delivery receipt after the board rendered it |
| POST | `/emergency/requests/{reference}/acknowledge` | nurse | Clinical acknowledgement |
| POST | `/emergency/requests/{reference}/resolve` | nurse | Close the request |
| POST | `/emergency/requests/{reference}/register` | nurse | Create an "Unidentified EMR-…" patient and visit |
| POST | `/emergency/requests/{reference}/reconcile` | nurse | Merge with a verified existing patient |

## Smart intake (`smart_intake.py`, `voice.py`, `ocr.py`, `returning.py`, `devices.py`)

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/intake/capabilities` | nurse | Which AI options are available and why not |
| POST | `/intake/extract` | nurse | Text or structured history to proposed fields and an emergency preview |
| POST | `/intake/questions` | nurse | Next relevant follow-up questions |
| POST | `/voice/transcribe` | nurse | Audio (with consent) to transcript and proposed fields |
| POST | `/ocr/scan` | nurse | Image or PDF (with consent) to text, warnings and proposed fields |
| POST | `/patients/{code}/verify` | nurse | Identity check, returns a 15-minute token |
| POST | `/patients/{code}/summary` | nurse + token | Previous conditions, medicines, allergies and history |
| PATCH | `/patients/{code}/demographics` | nurse + token | Add a verified date of birth |
| GET | `/devices/types` | clinical | Supported device kinds |
| POST | `/devices/readings` | nurse | Ingest a reading |
| POST | `/devices/simulate` | nurse | Synthetic simulator reading |
| GET | `/devices/readings` | clinical | Pending readings |
| POST | `/devices/readings/{reading_id}/review` | nurse | Confirm or reject a reading |

51 endpoints in total. Request and response models are in `backend/app/schemas/`.

## Error conventions

| Status | Meaning |
|---|---|
| 401 | No or expired session |
| 403 | Wrong role, or origin not allowed |
| 404 | Unknown patient, visit, alert or request |
| 409 | Conflict, for example a stale revision or a state change that is no longer allowed |
| 413 | Upload too large |
| 422 | Validation error |
| 429 | Rate limit (patient help, patient voice) |
| 503 | AI worker busy, or a model unavailable. Manual entry still works |
