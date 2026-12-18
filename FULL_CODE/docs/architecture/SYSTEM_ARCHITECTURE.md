# System architecture

Audience: judges, reviewers and developers joining the project.

The OPD Triage Assistant is a **modular monolith**: one FastAPI process, one React single-page
application and one relational database, started together by `FULL_CODE\start.bat`. There are no
microservices and no external AI APIs. Every model runs on the local machine.

## Overall system

```mermaid
flowchart LR
    subgraph Browser["Browser (React 19 + TypeScript + Vite)"]
        L[Landing page<br/>pages/landing]
        P[Patient portal<br/>pages/patient]
        N[Nurse workspace<br/>pages/nurse]
        M[Management portal<br/>pages/management]
    end

    subgraph API["FastAPI process (backend/app)"]
        MW[middleware<br/>origin check, no-store]
        R[api/routes<br/>10 routers, 51 endpoints]
        D[api/dependencies<br/>session + role checks]
        S[services<br/>assessments, patients, emergency,<br/>intake, speech, ocr, devices, reporting]
        RT[core/ai_runtime<br/>1 worker, queue of 3]
    end

    subgraph ML["ml/ (in-process library)"]
        SAF[safety<br/>validation, red flags,<br/>escalation, abstention]
        INF[inference.decide]
        MOD[(saved_models/h1.joblib<br/>SHA-256 pinned)]
    end

    DB[(PostgreSQL 18 on 127.0.0.1:55432<br/>or SQLite fallback)]
    W[faster-whisper<br/>large-v3-turbo]
    T[Tesseract OCR]

    P & N & M -->|/api via Vite proxy| MW --> R --> D --> S
    S --> INF --> SAF
    INF --> MOD
    S --> DB
    S --> RT --> W & T
```

| Layer | Location | Responsibility |
|---|---|---|
| Frontend | `FULL_CODE/frontend/src` | `app/` (routing, workspace shell, language), `pages/{landing,patient,nurse,management}`, `features/` (smart intake, voice, OCR, emergency, devices, queue, authentication), `components/{layout,common}`, `services/` (API clients), `hooks/`, `constants/`, `types/`, `styles/` |
| HTTP | `backend/app/main.py`, `middleware/`, `api/` | App factory, CORS, origin protection, exception handlers, routers, role-based dependencies |
| Configuration | `backend/app/core/` | `config.py` (environment), `security.py` (password hashing, signed cookies), `ai_runtime.py`, `exceptions.py` |
| Persistence | `backend/app/database/`, `models/`, `schemas/`, `alembic/` | Engine and session, 14 ORM tables, Pydantic request/response schemas, migrations 0001–0004 |
| Domain services | `backend/app/services/` | Assessment and safety adapter, patients and visits, emergency requests, smart-intake extraction, speech, OCR, devices, reporting |
| Prediction | `FULL_CODE/ml/` | Active pipeline (`data_processing`, `features`, `models`, `safety`, `inference`, `evaluation`, `training`), research in `experiments/`, retired code in `legacy/` |
| Simulation | `FULL_CODE/simulation/` | Two-doctor FCFS versus priority scheduling |
| Operations | `FULL_CODE/*.bat`, `scripts/` | Setup, start, tests, evaluation, submission, packaging |

The nurse workspace, the `/api/intake/h1-assessment` endpoint and the batch submission generator all
call the same function, `ml.inference.predictor.decide`. There is one implementation of the
decision policy.

## Roles

| Role | Signs in | Can do |
|---|---|---|
| Patient | No account. A signed HttpOnly check-in session cookie | Check in, speak the complaint, ask for help, read their own receipt |
| `nurse` | `demo.nurse` | Everything clinical: register, assess, override, acknowledge, smart intake, devices |
| `observer` | No demo account is seeded (the role is exercised by tests) | Read-only clinical views and emergency board; cannot act |
| `management` | `demo.management` | Aggregate analytics and model evaluation only; no individual clinical records |

Role checks live in `backend/app/api/dependencies.py` (`current_user`, `clinical_staff`,
`nurse_only`).

## Patient workflow

```mermaid
flowchart TD
    A[Open /patient] --> B{Needs help now?}
    B -- yes --> H[Press 'I need help now'<br/>POST /api/check-in/emergency]
    H --> H1[Request stored first<br/>emergency_requests]
    H1 --> H2[Patient sees 'received'<br/>only after a nurse screen rendered it]
    B -- no --> C[Enter details<br/>optionally speak the complaint<br/>POST /api/check-in/voice]
    C --> D[Submit POST /api/check-in]
    D --> E[Visit created, awaiting nurse assessment]
    E --> F[Private receipt<br/>GET /api/check-in]
    F --> G[Department shown only after<br/>a nurse confirms it]
```

## Nurse workflow

```mermaid
flowchart TD
    A[Sign in] --> B[New patient or queue]
    B --> C{Intake option}
    C --> C1[Manual entry]
    C --> C2[Voice intake]
    C --> C3[Scan document]
    C --> C4[Returning patient<br/>verify ID + date of birth]
    C2 & C3 & C4 --> V[Verify panel<br/>accept / edit / reject each value]
    V --> F[Form]
    C1 --> F
    F --> Q[Follow-up questions<br/>and live emergency check]
    F --> DV[Device readings<br/>nurse confirms]
    F --> S[Save and assess<br/>POST /api/patients or /visits/id/assess]
    S --> R{decide}
    R -- critical rule --> E[Level 1-2, Emergency/Casualty<br/>emergency alert]
    R -- cannot assess --> AB[ABSTAIN<br/>immediate nurse review]
    R -- otherwise --> M[Model suggestion<br/>level, department, red flags]
    E & AB & M --> N[Nurse decision<br/>approve or override with reason]
    N --> QU[Queue ordered by confirmed priority,<br/>then arrival]
    QU --> CS[Consultation, completed]
    N -. vitals change .-> RA[Reassess<br/>new revision]
```

## Management workflow

```mermaid
flowchart LR
    A[Sign in as management] --> B[Operations<br/>GET /api/analytics?days=N]
    A --> C[Model evaluation<br/>GET /api/model-evaluation]
    B --> B1[Visit volume, triage mix,<br/>department load, waiting times,<br/>emergency alerts, manual reviews, queue now]
    C --> C1[reports/evaluation/h1_results.json]
    C --> C2[reports/simulation/h1_simulation.json]
```

Management receives aggregates only. `test_management_receives_aggregates_and_cannot_open_clinical_records`
and the Playwright test `management opens aggregate operations and evaluation directly` check this.

## Emergency escalation

```mermaid
flowchart TD
    I[Saved intake] --> V[vital_validation.clean<br/>ranges, °F to °C, BP pairing]
    V --> R[escalation_rules.rules<br/>vital cut-offs + red-flag text]
    R --> F{Any evidence level ≤ 2?}
    F -- yes --> E[Priority = most urgent level<br/>department Emergency/Casualty<br/>source emergency_rules]
    E --> AL[EmergencyAlert row<br/>shown on every nurse screen]
    AL --> ACK[Nurse acknowledges<br/>audit_logs]
    F -- no --> AB{abstention.review_reason?}
    AB -- yes --> RV[ABSTAIN: nurse now]
    AB -- no --> MD[Model: level, emergency risk,<br/>department, red flags]
    MD --> FL{Emergency risk ≥ 0.12<br/>or red flag ≥ 0.40?}
    FL -- yes --> L2[Floor at Level 2,<br/>Emergency/Casualty]
    FL -- no --> ST[Model level, raised to any<br/>amber or infant floor]
    PB[Patient 'I need help now'<br/>or nurse Emergency button] --> ER[emergency_requests<br/>no form, no AI]
    ER --> BOARD[Nurse board, 3 s poll]
```

The emergency button path never waits for a model or for the AI worker. This is tested by
`test_emergency_request_not_blocked_by_running_transcription` and
`test_unavailable_classifier_still_checks_emergencies`.

## Request protection

`middleware/request_protection.py` rejects state-changing requests from origins outside the
configured list and marks API responses `Cache-Control: no-store`. Session cookies are signed with
`OPD_SESSION_SECRET`. They are `Secure` when a tunnel origin is configured. Passwords are hashed with
Argon2.

## Related documents

- [AI_ARCHITECTURE.md](AI_ARCHITECTURE.md): smart-intake components
- [API_REFERENCE.md](API_REFERENCE.md)
- [DATABASE_ARCHITECTURE.md](../database/DATABASE_ARCHITECTURE.md)
- [ML_ARCHITECTURE.md](../machine_learning/ML_ARCHITECTURE.md) and [SAFETY_ENGINE.md](../machine_learning/SAFETY_ENGINE.md)
