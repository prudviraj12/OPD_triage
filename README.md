# OPD Triage Assistant

**Team M1887 · Use case H1 · Zenith 2K26 problem statement HC-01 · MLR Institute of Technology**

A local, nurse-in-the-loop triage assistant for a busy outpatient department. It recommends a
priority level, a department and warning signs for every arrival, or sends the visit straight to a
nurse when it cannot assess it safely. A nurse confirms every decision.

> Research prototype built on the organisers' synthetic data. It is **not clinically validated** and
> must not be used for real patients.

## Problem statement

A district-hospital OPD receives about 800 visits a day, and two first-contact doctors see them in
arrival order. A nurse has roughly one minute to screen each arrival, and complaints come in
English, Hindi, Telugu and transliterated mixes. HC-01 asks for an assistant that:

- predicts a five-level triage priority, the department and the official red-flag codes from intake
  information only,
- never misses emergencies cheaply: the organisers' scorer charges 20 for a missed emergency
  and much less for over-triage,
- applies hard-coded escalation rules, handles missing and implausible vital signs, and abstains
  when a visit cannot be assessed,
- writes the official `submission/H1_predictions.csv`,
- as a stretch goal, simulates FCFS against priority scheduling for two doctors using the arrival log.

## Proposed solution

1. **Safety rules first.** Every vital sign is validated, then deterministic rules check vital-sign
   cut-offs and multilingual red-flag phrases. A critical finding sends the visit to Emergency
   immediately, without the model.
2. **Abstain when unsafe.** Visits with no usable complaint and almost no vitals, or with
   conflicting readings, go straight to a nurse (`ABSTAIN`).
3. **Model for the rest.** A sparse logistic-regression model on character and word n-grams plus
   structured vitals predicts level, department, emergency risk and red flags. Rules can raise its
   level but never lower it.
4. **Nurse decides.** The nurse approves or overrides with a reason, and the patient joins a queue
   ordered by confirmed priority.

The same decision function serves the web application, the API and the submission generator.

## Features

| Area | Features |
|---|---|
| Triage | Five levels, department routing, 30 official red-flag codes, emergency alerts, abstention, measurement checks with raw values kept, reassessment with revision history |
| Nurse workspace | Queue, dashboard, alerts board, patient history, override with reason, fictional presets |
| Patient portal | Self check-in, private receipt, "I need help now" button, spoken complaint |
| Smart intake | Local voice transcription (English, Hindi, Telugu), document scanning (OCR), rule-based field extraction with per-field nurse verification, follow-up questions, returning-patient verification, device-reading simulator |
| Management | Aggregate operations analytics, model evaluation, simulated waiting times |
| Security | Role-based access (nurse, observer, management), Argon2 passwords, signed cookies, origin checks, no clinical data in audit logs |

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS 4, TanStack Query, Three.js heart model |
| Backend | Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic |
| Database | PostgreSQL 18 (optional) or SQLite (default) |
| Machine learning | scikit-learn 1.7.2, NumPy, pandas, joblib |
| Speech and OCR (optional) | faster-whisper large-v3-turbo, Tesseract OCR, OpenCV, PyMuPDF |
| Testing | pytest, Vitest, Playwright |

## System architecture

```mermaid
flowchart LR
    subgraph Browser["Browser: React + TypeScript"]
        P[Patient portal]
        N[Nurse workspace]
        M[Management]
    end
    subgraph API["FastAPI (one process, 127.0.0.1)"]
        R[Routes + role checks]
        S[Services: assessments, patients,<br/>emergency, smart intake, reporting]
        AI[AI worker: Whisper, Tesseract]
    end
    subgraph ML["ml/ package"]
        SR[Safety rules]
        D[decide]
        MOD[(h1.joblib<br/>SHA-256 pinned)]
    end
    DB[(PostgreSQL or SQLite)]
    P & N & M -->|/api| R --> S
    S --> D --> SR
    D --> MOD
    S --> DB
    S --> AI
    G[generate_submission.bat] --> D
```

It is a modular monolith: one API process, one single-page app and one database, all on the local
machine, with no external AI services. Details: [SYSTEM_ARCHITECTURE.md](FULL_CODE/docs/architecture/SYSTEM_ARCHITECTURE.md).

## Machine-learning architecture

| Part | Detail |
|---|---|
| Inputs | Intake columns only: age, months, sex, pregnancy, arrival mode, BP, pulse, temperature, SpO₂, complaint, conditions, medications. No visit IDs, timing, labs, ECG or imaging |
| Text features | Character TF-IDF (2–5-grams, ×3) and word TF-IDF (1–2-grams, ×2) on the normalised original text, with no translation |
| Structured features | Scaled age and vitals, bands, cleaning status and missingness (×0.6) |
| Heads | Logistic regression (`C=9`, liblinear) for level, department, emergency (binary) and 30 one-vs-rest red flags |
| Thresholds | Emergency 0.12, red flag 0.40, chosen on August 23–26 with the official scorer |
| Training | Chronological: fit before August 23, tune August 23–26, hold out August 27–29, then refit on all 21,455 labelled visits |

Details: [ML_ARCHITECTURE.md](FULL_CODE/docs/machine_learning/ML_ARCHITECTURE.md) and
[MODEL_TRAINING.md](FULL_CODE/docs/machine_learning/MODEL_TRAINING.md).

## Safety rules

- **Measurement checks:** plausible ranges; °F converted to °C; BP needs a valid pair; the raw value
  is always kept.
- **Level 1:** life-threatening phrases, SpO₂ < 85, age-specific severe hypotension, child pulse < 60, shock.
- **Level 2:** any red-flag code (29 multilingual phrase families plus context rules), SpO₂ < 92,
  age-specific tachycardia or bradycardia, dangerous BP, severe pregnancy hypertension.
- **Floors:** amber vitals give at least Level 3; infants under three months at least Level 4.
- **Negation:** "no chest pain", "सीने में दर्द नहीं है" and "gunde noppi ledu" are not counted.
- **Abstention:** an uninformative complaint with at most one usable vital, conflicting or
  implausible readings, or an unknown infant age.
- **Routing:** Level 1–2 always go to Emergency/Casualty; under-12s go to Paediatrics instead of
  General Medicine or Chest.

Details: [SAFETY_ENGINE.md](FULL_CODE/docs/machine_learning/SAFETY_ENGINE.md).

## Database overview

There are 14 tables, managed by Alembic migrations 0001–0004: users, departments, patients, visits, intake
revisions, vital signs, complaints (original text kept verbatim), assessments, nurse decisions,
emergency alerts, emergency requests, field provenance, device readings and audit logs. SQLite is
used by default; set `DATABASE_URL` for PostgreSQL. ER diagram and table guide:
[DATABASE_ARCHITECTURE.md](FULL_CODE/docs/database/DATABASE_ARCHITECTURE.md).

## Installation prerequisites

| Requirement | Notes |
|---|---|
| Windows 10 or 11 | Commands below are for Command Prompt |
| Python 3.12 | Must be on PATH or available through the `py` launcher |
| Node.js 22 with npm | For the frontend |
| Google Chrome | For browser tests and camera or microphone demos |
| `H1_OPD_Triage_Assistant.zip` | The organiser-provided package. Place it **next to this README** (or set `H1_PACKAGE` to its extracted folder). It is not redistributed in this repository |
| Internet access during setup | For pip and npm packages |

## Setup (Windows)

```bat
cd OPD_triage\FULL_CODE
setup.bat
```

`setup.bat` creates `..\.venv`, installs `requirements.txt` and the locked frontend packages, and
writes a local `.env` with a random session secret. It then **prepares the model** (next section),
applies database migrations, and creates the fictional demo accounts.

## Model preparation

The trained model (`FULL_CODE\ml\saved_models\h1.joblib`, about 25 MB) is not stored in Git, as the
organisers require. On a fresh clone `setup.bat` rebuilds it automatically from the organiser package.
Before running `evaluate_models.bat`, also build the historical holdout checkpoint with:

```bat
prepare_model.bat
```

This command:

1. extracts the official package to `.opd\official\`,
2. refits the recorded production configuration (logistic regression, thresholds 0.12 and 0.40) on
   all 21,455 labelled visits,
3. **keeps the file only if its SHA-256 equals the pinned production fingerprint**
   `afd3e9803936dc801c8febfa0e6d2ad0e7bc7288eb01c8ac82187be7022933bf`, and never overwrites an
   existing model,
4. rebuilds the historical August 1–26 checkpoint (`ml\saved_models\hybrid\heads27.joblib`) that
   `evaluate_models.bat` scores on the holdout.

The application, API and submission generator refuse any model file with a different fingerprint.
Do not run `train_models.bat`. It re-runs threshold selection and would replace the model.

## Start the application

```bat
start.bat
```

Open **http://127.0.0.1:5173**. API documentation is at http://127.0.0.1:8000/docs. Both servers
listen on `127.0.0.1` only. Press Ctrl+C to stop them.

## Demo accounts

No password is shipped with the code.

- `setup.bat` creates two fictional accounts, **`demo.nurse`** and **`demo.management`**, with a
  password generated on your machine. It is saved in `.opd\demo-credentials.txt` next to this
  README. That folder is git-ignored.
- On the sign-in page, **Sign in as demo nurse** and **Sign in as demo manager** use that local
  password automatically.
- To choose your own password, add `OPD_DEMO_PASSWORD=<your password>` to the project-root `.env`
  before running `setup.bat`. To change it later, run:
  `..\.venv\Scripts\python.exe -m backend.app.demo.seed --reset-demo-password`
- Use fictional data only and keep the demo off public networks.

## Optional: voice and document scanning

```bat
setup_intake.bat
```

This installs faster-whisper, OpenCV, PyMuPDF and Tesseract (through winget) and downloads the
speech model (about 1.6 GB). Manual entry and emergency assistance work without it. See
[INSTALLATION.md](FULL_CODE/docs/operations/INSTALLATION.md).

## Testing

```bat
run_tests.bat            rem pytest, Vitest, type-checked production build
run_tests.bat --browser  rem plus 21 Playwright browser tests in Chrome
```

Latest run with `setup_intake.bat` installed: pytest 182 passed and 3 skipped (the skipped tests
need optional ensemble checkpoints), Vitest 13 passed, and Playwright 21 passed. On a fresh clone
after `setup.bat` alone, the voice and OCR tests are skipped (pytest 139 passed, 15 skipped), and 3
browser tests that drive the microphone and the document scanner need `setup_intake.bat` first.
Tests use temporary databases and random per-run passwords. See
[TESTING.md](FULL_CODE/docs/operations/TESTING.md).

## Evaluation results

Holdout of 2,285 labelled visits (August 27–29), scored with the organisers' `evaluate.py`
(`evaluate_models.bat`):

| Metric | Supplied baseline | H1 assistant |
|---|---:|---:|
| Official primary score (range −0.6 to 1.0) | 0.4280 | **0.9192** |
| Emergency recall, including nurse referrals | 49.41 % | **98.82 %** (84 / 85) |
| Missed true emergencies | 43 | **1** |
| Department accuracy | 63.96 % | 97.32 % |
| Red-flag micro-F1 | 0.354 | 0.777 |
| Exact level accuracy (non-abstained) | 62.66 % | 95.51 % |
| Abstained | 1.31 % | 5.43 % |

Two-doctor simulation on the same holdout: priority scheduling cut the mean wait of true
emergencies from **14.21 to 0.89 minutes** (−93.7 %). Non-emergency waits rose from 16.98 to 17.52
minutes.

These are holdout results on synthetic data. Hidden-test accuracy is known only to the organisers.
The multilingual rules were written after studying the holdout misses, so the holdout is no longer
fully blind. Full breakdown: [MODEL_EVALUATION.md](FULL_CODE/docs/machine_learning/MODEL_EVALUATION.md).

## Generate and validate predictions

```bat
generate_submission.bat   rem writes submission\H1_predictions.csv from the verified model
validate_submission.bat   rem checks it with the organisers' loader and schema rules
simulate_queue.bat        rem FCFS vs priority simulation, writes FULL_CODE\reports\simulation\
evaluate_models.bat       rem holdout benchmark against the supplied baseline
package_submission.bat    rem builds M1887_H1.zip from a fresh clone of the committed branch
```

The submission has 8,872 rows with the columns
`visit_id, triage_level, department, red_flags, confidence`. ABSTAIN rows leave department and
confidence blank.

## Repository layout

```
README.md, .gitignore
submission/H1_predictions.csv
FULL_CODE/
  *.bat            setup, start, tests, model preparation, evaluation, submission, packaging
  backend/         FastAPI app (api, core, middleware, database, models, schemas, services) and Alembic
  frontend/        React app (pages by role, features, components) and Playwright tests
  ml/              active pipeline (data_processing, features, models, safety, inference, evaluation,
                   training), research in ml/experiments/, retired code in ml/legacy/
  simulation/      two-doctor scheduling
  reports/         evaluation, simulation, performance and experiment results
  scripts/         setup, deployment, testing, evaluation, submission helpers
  requirements/    base and optional dependency sets
  tests/           safety, machine_learning, integration
  notebooks/       model walkthrough notebook
  docs/            documentation index: FULL_CODE/docs/README.md
```

HC-01 requirement-by-requirement mapping:
[REQUIREMENTS_MAPPING.md](FULL_CODE/docs/problem_statement/REQUIREMENTS_MAPPING.md).

## Known limitations

- Trained and evaluated on synthetic data only. Not clinically validated.
- One holdout emergency is still missed: "BP very high + pain in head" with no BP recorded.
- The Management → Model evaluation screen shows the stored training report
  (`reports/evaluation/h1_results.json`, primary score 0.8667). It was written before the
  multilingual rules. The current benchmark is the 0.9192 above.
- Speech supports only English, Hindi and Telugu. OCR reads printed text, not handwriting.
- Only a synthetic device simulator exists.
- No timed nurse usability study has been done, so the 60-second target is unverified.
- Emergency alerts reach nurse screens by 3-second polling.

Complete list: [LIMITATIONS.md](FULL_CODE/docs/operations/LIMITATIONS.md).
