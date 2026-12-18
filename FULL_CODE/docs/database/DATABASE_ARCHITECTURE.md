# Database architecture

Audience: developers and reviewers. This describes the schema as defined in
`backend/app/models/` and migrated by Alembic revisions 0001–0004. The restructuring moved code only.
Table names, columns, keys and migration history are unchanged, and `alembic check` reports no
pending operations.

## Engines

| Engine | When | Where |
|---|---|---|
| PostgreSQL 18 | `DATABASE_URL` is set in the project-root `.env` | Project-local cluster in `.opd/pgdata` on `127.0.0.1:55432`. `start.bat` starts it through `scripts.deployment.start.ensure_project_postgres` |
| SQLite | `DATABASE_URL` is not set | `.opd/demo.sqlite3`. Tests and browser tests use temporary SQLite files |

Both engines run the same migrations. `test_database_persistence_across_app_instances` and the
migration tests cover SQLite. Migration 0004 was also checked on a disposable PostgreSQL cluster
(upgrade, `alembic check`, downgrade, upgrade).

## Code layout

| Concern | Location |
|---|---|
| Declarative base | `backend/app/database/base.py` |
| Engine creation (`pool_pre_ping` on PostgreSQL; foreign keys and WAL on SQLite) | `backend/app/database/connection.py` |
| Session factory and FastAPI `get_db` dependency | `backend/app/database/session.py` |
| ORM models | `backend/app/models/` (`user`, `department`, `patient`, `visit`, `assessment`, `emergency`, `audit`, `intake_data`, `timestamps`) |
| Validation schemas (Pydantic) | `backend/app/schemas/` |
| Queries and business rules | `backend/app/services/patients/visits.py`, `identity.py`, `services/emergency/`, `services/devices/`, `services/reporting/` |
| Audit logging | `services/patients/visits.audit()` writes `audit_logs` |
| Migrations | `backend/alembic/versions/0001`–`0004`. The queue uses index `ix_visit_queue` (status, priority, arrived_at) |
| Demo seed | `backend/app/demo/seed.py` (fictional accounts and the official department catalogue) |

Models use SQLAlchemy 2 `Mapped` columns and string foreign keys without ORM `relationship()`
objects. Services join explicitly.

## Entity relationship diagram

```mermaid
erDiagram
    patients ||--o{ visits : "has"
    patients |o--o{ patients : "merged_into_id"
    departments ||--o{ visits : "routed to"
    users ||--o{ visits : "created_by"
    visits ||--o{ intakes : "revisions"
    intakes ||--|| vital_signs : "one per intake"
    intakes ||--|| complaints : "one per intake"
    intakes ||--o{ intake_field_sources : "provenance"
    visits ||--o{ assessments : "has"
    intakes ||--o{ assessments : "assessed"
    departments ||--o{ assessments : "suggests"
    visits ||--o{ nurse_decisions : "has"
    assessments ||--o{ nurse_decisions : "reviewed by"
    intakes ||--o{ nurse_decisions : "for"
    users ||--o{ nurse_decisions : "nurse_id"
    departments ||--o{ nurse_decisions : "assigns"
    visits ||--o{ emergency_alerts : "raises"
    intakes ||--o{ emergency_alerts : "from"
    users ||--o{ emergency_alerts : "acknowledged_by"
    visits |o--o{ emergency_requests : "registered as"
    users ||--o{ emergency_requests : "created_by / acknowledged_by"
    visits |o--o{ audit_logs : "about"
    users |o--o{ audit_logs : "actor"
    users |o--o{ device_readings : "submitted_by / reviewed_by"

    users {
        int id PK
        string username UK
        string display_name
        string password_hash "Argon2"
        string role "nurse | observer | management"
        bool active
    }
    departments {
        int id PK
        string name UK
    }
    patients {
        int id PK
        string code UK
        string name
        date date_of_birth
        string identity_status
        int merged_into_id FK
        datetime created_at
    }
    visits {
        int id PK
        int patient_id FK
        string status
        datetime arrived_at
        int revision
        int mutation
        int priority "1-5, CHECK"
        int department_id FK
        string creation_key UK "idempotent create"
        string creation_digest
        string demo_scenario
        datetime consultation_at
        datetime completed_at
        int created_by FK
    }
    intakes {
        int id PK
        int visit_id FK
        int revision "UK with visit_id"
        int age
        int age_months
        string gender
        string pregnant
        string arrival_mode
        text history
        text conditions
        text medications
        text allergies
        datetime created_at
    }
    vital_signs {
        int id PK
        int intake_id FK "UK"
        float systolic
        float diastolic
        float heart_rate
        float respiratory_rate
        float temperature
        float spo2
        json unavailable
    }
    complaints {
        int id PK
        int intake_id FK "UK"
        text original "verbatim, any language"
        string language
        float duration_hours
        int severity
    }
    assessments {
        int id PK
        int visit_id FK
        int intake_id FK
        string status
        int priority "1-5, CHECK"
        int department_id FK
        string source
        json details "evidence, audit, confidence"
        datetime created_at
        int created_by FK
    }
    nurse_decisions {
        int id PK
        int visit_id FK
        int intake_id FK
        int assessment_id FK
        int nurse_id FK
        string action
        int priority "1-5, CHECK"
        int department_id FK
        text reason
        datetime created_at
    }
    emergency_alerts {
        int id PK
        int visit_id FK
        int intake_id FK
        json flags
        datetime created_at
        datetime acknowledged_at
        int acknowledged_by FK
    }
    emergency_requests {
        int id PK
        string reference UK
        string source
        string open_key "unique index: one open request"
        string request_key UK
        string requester_key
        json conditions
        string location
        int repeat_count
        datetime created_at
        datetime last_pressed_at
        datetime first_seen_at
        datetime acknowledged_at
        int acknowledged_by FK
        int visit_id FK
        datetime resolved_at
        string resolution
        int created_by FK
    }
    intake_field_sources {
        int id PK
        int intake_id FK
        string field
        string source
        string status
        float confidence
        int verified_by FK
        datetime created_at
    }
    device_readings {
        int id PK
        string device_id
        string device_type
        string kind
        float value
        string unit
        float raw_value
        string raw_unit
        datetime measured_at
        datetime received_at
        bool synthetic
        string status
        int submitted_by FK
        int reviewed_by FK
        datetime reviewed_at
    }
    audit_logs {
        int id PK
        int visit_id FK
        int actor_id FK
        string action
        json details
        datetime created_at
    }
```

## Tables

| Table | Purpose | Important rules |
|---|---|---|
| `users` | Staff accounts | `username` unique. Passwords hashed with Argon2. Roles: `nurse`, `observer`, `management` |
| `departments` | Department catalogue | Migration 0003 seeds the 13 official departments. Retired names stay so that old records keep their meaning |
| `patients` | People | `code` unique. `identity_status` marks unidentified emergency patients. `merged_into_id` records a reconciliation |
| `visits` | One OPD attendance | `priority` CHECK 1–5. `creation_key` unique index makes registration retries idempotent. `revision` and `mutation` give optimistic concurrency |
| `intakes` | Intake revisions | (`visit_id`, `revision`) unique. Reassessment adds a revision, never overwrites one |
| `vital_signs` | Measurements for one intake | One row per intake. `unavailable` lists measurements the nurse could not take |
| `complaints` | Chief complaint | One row per intake. `original` keeps the text exactly as entered, in any language or script |
| `assessments` | Assistant output | `source` is `emergency_rules`, `official_dataset_model` or `manual_review`. `details` keeps evidence, raw and cleaned measurements and confidence |
| `nurse_decisions` | Human confirmation or override | `priority` CHECK 1–5. Overrides carry a `reason` |
| `emergency_alerts` | Rule-triggered alerts | Acknowledgement records the nurse and time |
| `emergency_requests` | Button-press requests (patient or nurse) | `open_key` unique index allows one open request per requester. `request_key` unique makes nurse retries idempotent. `first_seen_at` set only when a nurse screen confirms receipt |
| `intake_field_sources` | Which source supplied each field and how the nurse verified it | Stores no values |
| `device_readings` | Device or simulator readings | Stay `pending` until a nurse confirms. `synthetic` marks simulator output |
| `audit_logs` | Event trail | Event names, counts and identifiers. No transcripts, document text or dates of birth |

## Migrations

| Revision | Adds |
|---|---|
| `0001_initial_opd_triage_schema` | Users, departments, patients, visits, intakes, vitals, complaints, assessments, decisions, alerts, audit |
| `0002_visit_request_keys_and_alerts` | `visits.creation_key` (unique) and `creation_digest` for idempotent registration; index on `emergency_alerts.intake_id` |
| `0003_h1_intake` | Infant age in months, pregnancy, arrival mode; seeds the official department catalogue |
| `0004_smart_intake` | `patients.date_of_birth`, `identity_status`, `merged_into_id`; `emergency_requests`, `intake_field_sources`, `device_readings`. Reversible with `alembic downgrade 0003` |

Commands, from `FULL_CODE`:

```bat
..\.venv\Scripts\python.exe -m alembic current
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m alembic check
```

`setup.bat` runs `scripts.setup.bootstrap`, which applies migrations and seeds the demo accounts.

## Data protection

Only fictional data belongs in this database. The database, `.env`, `.opd/` and local SQLite files
are excluded from Git. Audio, images, PDFs, transcripts and OCR text are processed in memory and never
stored.
