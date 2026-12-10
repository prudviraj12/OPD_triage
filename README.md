# OPD Triage Assistant

Zenith 2K26 · Healthcare-01 · Team M1887 · MLR Institute of Technology

The brief describes a government hospital with approximately 800 OPD arrivals daily, two doctors, and less than a minute for each nurse screening. This local prototype lets a nurse capture intake, flag a possible emergency immediately, and confirm the priority and destination for the patient queue.

> Research and hackathon prototype. Not clinically validated. All recommendations require assessment by qualified medical staff.

## Start on Windows

Use Python 3.12 and Node.js 22 with npm. Enter these commands in the project directory in Command Prompt.

```
setup.bat
start.bat
```

Open the [public overview](http://127.0.0.1:5173/), [nurse workspace](http://127.0.0.1:5173/workspace), or [FastAPI documentation](http://127.0.0.1:8000/docs). Sign in with **demo.nurse** and **TriageDemo!26**, or choose **Sign in as demo nurse**. Setup installs packages in `.venv` and `frontend/node_modules`, applies migrations, trains local demo classifiers when needed, and seeds the fictional workspace. Start runs both services on loopback. Ctrl+C stops the frontend and backend.

### Choose an entry point

- **Patient** opens a mobile check-in form. A submission enters the nurse queue and receives a private browser receipt. The receipt shows the department after a nurse confirms it. [Patient check-in](http://127.0.0.1:5173/patient)
- **Nurse** opens the existing clinical workspace. Staff can review patient check-ins alongside registered visits. [Nurse workspace](http://127.0.0.1:5173/workspace)
- **Management** opens aggregate operational reporting. In a seeded demo, choose **Sign in as demo manager**. The management role can read analytics and evaluation and cannot open patient records or perform clinical actions. [Hospital operations](http://127.0.0.1:5173/management)

For an existing installation, rerun setup to install the landing renderer and provision the check-in service identity and demo management account. The new pathways reuse the existing schema. The scene storyboard, asset licence, access boundaries and verification results are in the [UI progress report](UI_PROGRESS.md).

### Database settings

PostgreSQL is the primary database. Set `DATABASE_URL` in `.env` to `postgresql+psycopg://USER:PASSWORD@127.0.0.1:5432/opd_triage` using a project account and an existing database. Percent-encode URL special characters in the password. Run `setup.bat` to migrate and seed. The project workspace on this workstation uses isolated PostgreSQL 18 on port `55432` with an application role. `start.bat` can restart that local cluster when its project configuration is present.

With `DATABASE_URL` blank, the app uses SQLite in `.opd/demo.sqlite3`. A fresh setup without a database URL uses this fallback and works without Docker. The diagnostic endpoint `/api/health` reports the active database. See [.env.example](.env.example) for settings. Use `OPD_FRONTEND_PORT` and `OPD_API_PORT` if the standard ports are occupied.

### Local multilingual model

The base setup enables a Unicode-aware matcher for English, Telugu, Hindi, and common transliterated or mixed-language expressions. The matcher preserves original wording and labels negated and uncertain mentions. This workstation has the multilingual E5-small CPU encoder. On another machine, install it with `setup_nlp.bat` and set `OPD_NLP_PATH=.opd/nlp` before restarting. The setup downloads the weights once, and inference reads local files. Semantic candidates are presented as uncertain for nurse confirmation. If configured weights cannot load, the matcher remains available for review and the assessment abstains.

## Workflow and design decisions

| Problem in the brief | Implemented workflow |
| --- | --- |
| First-come queue | Independent emergency alerts take precedence, followed by confirmed Levels 1–2, a visible review lane, and confirmed Levels 3–5. Arrival time orders visits within each priority. |
| Short nurse screening window | A single intake screen accepts typed complaints, readings and explicit unavailable values. A preview runs on partial intake, then registration persists the visit and any alert in one transaction. |
| Incomplete or uncertain information | A separate assessment parses symptoms and considers two XGBoost scores, missing essentials, contradictions, language and training input ranges. Abstention leaves model priority empty and moves the visit to manual review. |
| Nurse accountability | Staff can confirm symptoms, approve, choose a priority, correct a department, and reassess. New intake revisions retain the original complaint, suggestions and decisions. |
| Emergency workflow | The independent rules escalate to Level 1. A nurse can acknowledge alerts and document a different final priority or department. Acknowledgement alone leaves the visit escalated until a nurse decision is saved. |

### Demonstration

1. Open **New patient** and load **Illustrative emergency**. The supplied chest pain and breathing difficulty scenario with BP 85/55 and SpO₂ 88% produces a safety banner during intake.
2. Save. The assessment shows Level 1, Emergency Medicine, contributing flags and the alert. Acknowledge it and approve or document the nurse decision.
3. Load **Routine complaint** and approve its suggestion. Open **Patient queue** to see the confirmed priority and department. Use **Start consultation** and **Mark completed** on the visit.
4. Load **Telugu complaint** or **Hindi complaint** and review the original wording. Use **Confirm selected symptoms** to save your checklist and rerun the assessment.
5. Load **Ambiguous complaint**, **Unavailable vital signs**, **Emergency rule override**, or **Model unavailable** to demonstrate manual review or independent escalation.
6. Use **Patient history** to inspect a prior decision, compare reassessment revisions or create a returning visit. **Analytics** uses persisted fictional records. **Model evaluation** reads the saved holdout report.

## Architecture

```mermaid
flowchart TD
    UI["React nurse workspace"] --> Check["Partial intake safety check"]
    UI --> Register["FastAPI registration and revisions"]
    Check --> Rules["Independent emergency rules"]
    Register --> Rules
    Register --> DB[("PostgreSQL or SQLite")]
    Rules -->|Persist escalated visit and alert| DB
    UI --> Assess["Assessment request after intake"]
    Assess --> NLP["Multilingual complaint extraction"]
    NLP --> Models["Triage and department XGBoost"]
    Models --> Policy["Abstention and explanation"]
    Policy --> DB
    UI --> Review["Nurse approval, override and consultation"]
    Review --> DB
    DB --> Reporting["Queue, history and analytics"]
    Reporting --> UI
```

- `frontend/` contains React, Vite, TypeScript, Tailwind CSS, React Router, React Hook Form, Zod, TanStack Query, Lucide and Recharts. The frontend polls the queue and active alerts and refreshes affected views on writes.
- `backend/` contains FastAPI and Pydantic routes, Argon2 password verification, staff roles, SQLAlchemy models, Alembic revisions and transactional services. Signed HttpOnly cookies protect staff endpoints. Each intake snapshot has its own complaint and vital signs. Nurse decisions reference the assessment they used.
- `ml/` contains the synthetic generator, CSV validator, patient-group splits, baseline classifier, two XGBoost pipelines, local Joblib persistence and reproducible holdout reporting.
- `tests/` contains Pytest workflow and training tests. `frontend/src/` includes Vitest tests, and `frontend/e2e/` contains Playwright workflows.

### REST entry points

| Area | Routes |
| --- | --- |
| Authentication | `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/logout` |
| Patient self-service | `POST /api/check-in/session`, `POST /api/check-in`, `GET /api/check-in`, `POST /api/check-in/forget` |
| Intake and history | `POST /api/patients`, `GET /api/patients`, `GET /api/patients/{code}`, `POST /api/patients/{code}/visits` |
| Emergency | `POST /api/intake/emergency-check`, `GET /api/alerts`, `POST /api/alerts/{id}/acknowledge` |
| Assessment | `GET /api/visits/{id}`, `POST /api/visits/{id}/assess`, `POST /api/visits/{id}/reassess` |
| Staff decisions | `POST /api/visits/{id}/decision`, `PATCH /api/visits/{id}/status` |
| Reporting | `GET /api/dashboard`, `GET /api/queue`, `GET /api/analytics`, `GET /api/model-evaluation` |
| Configuration and readiness | `GET /api/meta`, `GET /api/demo-cases`, `GET /api/health` |

Intake routes persist measurements and original complaints. The assessment route returns structured symptoms, triage level and the department together. Validation failures return field issues. Revision checks detect concurrent edits. Intake request keys keep a retried registration from creating a duplicate visit.

## Data and evaluation

The organiser dataset of approximately 30,000 synthetic records is pending. A default run generates 1,500 development-only records using seed 1887. The recorded holdout contains 225 records, with 1,050 for training and 225 for validation. Demo reference labels come from fictional profiles. These profiles closely associate symptom groups with departments, which makes the measured department task easier.

| Metric | Synthetic holdout | Hackathon target |
| --- | ---: | ---: |
| Triage classifier accuracy | 56.0% | ≥85% |
| Department classifier accuracy | 100.0% | ≥85% |
| Model-only emergency recall | 58.3% (14/24) | — |
| Safety rules plus model emergency recall | 75.0% (18/24) | ≥95% |
| System abstention | 23.1% (52/225) | — |
| Model under-triage / over-triage | 18.7% / 25.3% | — |
| Warm assessment p50 / p95 | 8.2 / 9.4 ms | <3 s response time |

The reported holdout and HTTP benchmark used the demonstration matcher. Warm assessment timing includes local safety checks, text extraction, model scoring and abstention. The measured scope excludes HTTP, browser rendering, database access and initial artifact loading. A separate PostgreSQL localhost benchmark measured registration plus assessment over HTTP. The first request took 7.47 s. Across 25 warm runs, p50 was 144 ms and p95 was 286 ms. Emergency checks can run during model loading. The saved report also includes macro precision, recall, F1, confusion matrices and language-specific results. No official dataset evaluation has been performed.

### Generate, retrain and import

```bat
.venv\Scripts\python.exe -m ml.generate --count 1500
train_models.bat
.venv\Scripts\python.exe -m ml.evaluate
```

Generate 30,000 records on demand using `.venv\Scripts\python.exe -m ml.generate --count 30000`. See the dataset guide for canonical columns, mappings and organiser split requirements. Use this command with the official CSV when it becomes available. [Dataset guide](data/README.md)

```bat
train_models.bat --source official --input path\organiser.csv --mapping data\column_mapping.json
```

Use the organiser’s patient and encounter identifiers to check leakage. When an organiser train/test split exists, the test groups stay untouched and validation can be taken from training groups. The trainer fits preprocessing on the training partition, uses validation for early stopping, and writes the frozen test partition and metrics under `ml/saved_models/`. Keep imported data and trusted local Joblib artifacts in the local environment.

## Tests and operating limits

```bat
run_tests.bat
run_tests.bat --browser
seed_demo.bat
```

Redesign verification passed 23 Pytest tests, 5 Vitest tests, 9 Playwright Chrome workflows and the TypeScript/Vite build. See the [UI progress report](UI_PROGRESS.md) for the route and visual checks. Alembic ran against PostgreSQL 18 and SQLite. The live PostgreSQL smoke check verified sign-in, queue, activity and Swagger. A repeat of the 225-record holdout with local Transformers produced 75.0% system emergency recall and 23.1% abstention, with warm assessment p50 of 4.8 ms and p95 of 20.6 ms.

The browser tests use an installed Chrome by default and a separate temporary SQLite database. Set `OPD_PLAYWRIGHT_CHANNEL=msedge` to use Edge. Browser test servers use ports `5174` and `8001`. The seed command is safe to rerun and preserves existing visits.

Safety rules and provisional labels live in [demo_rules.json](backend/app/safety/demo_rules.json) and [triage_labels.json](backend/app/services/triage_labels.json). The BP and oxygen demo triggers use the supplied illustrative readings. The models require six complete vitals, severity and duration before suggesting a nonemergency priority. The matcher covers a limited set of expressions, and the synthetic model abstains on pediatric ages outside its training support. Real-world use would require a validated clinical protocol, local language evaluation, calibrated scores, privacy review and a deployment assessment. Use fictional patient records in this demonstration.
