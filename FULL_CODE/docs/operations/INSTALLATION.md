# Installation (Windows)

Audience: judges and team members setting up the prototype on a Windows 11 laptop. All commands
are for **Command Prompt** and run from the `FULL_CODE` folder. Every batch file changes to its own
folder first, so it can be started from anywhere.

## Prerequisites

| Tool | Version |
|---|---|
| Python | 3.12 (the `py` launcher is used when present) |
| Node.js with npm | 22 |
| Google Chrome | Only for browser tests and camera/microphone demos |
| Official package | `H1_OPD_Triage_Assistant.zip` next to the root `README.md`, or `H1_PACKAGE` set to the extracted folder |
| Production model | Not in Git. `setup.bat` (or `prepare_model.bat`) rebuilds `FULL_CODE\ml\saved_models\h1.joblib` from the official package and keeps it only if its SHA-256 matches the pinned fingerprint |

## 1. Base application

```bat
cd C:\path\to\OPD_triage\FULL_CODE
setup.bat
start.bat
```

`setup.bat`:

1. creates `..\.venv` (Python 3.12) if it is missing,
2. installs `requirements.txt`, which points to `requirements\base.txt`,
3. installs the locked frontend packages (`npm ci`),
4. runs `scripts.setup.bootstrap`, which verifies the model fingerprint, applies Alembic
   migrations and seeds the fictional demo accounts.

`start.bat` (`scripts.deployment.start`) checks that ports 8000 and 5173 are free, starts the
project PostgreSQL if configured, then runs Uvicorn (API) and Vite (UI) on `127.0.0.1`. Open
http://127.0.0.1:5173. Press Ctrl+C to stop both.

Demo accounts: `demo.nurse` and `demo.management`. No password ships with the code. Setup generates one
and saves it in `.opd\demo-credentials.txt`, or uses `OPD_DEMO_PASSWORD` from `.env`. The demo
sign-in buttons use it automatically. Reset it with
`..\.venv\Scripts\python.exe -m backend.app.demo.seed --reset-demo-password`. Use fictional data only
and keep the demo off public networks.

## 2. Database choice

| Setting in the project-root `.env` | Database |
|---|---|
| No `DATABASE_URL` | SQLite at `.opd\demo.sqlite3` |
| `DATABASE_URL=postgresql+psycopg://…` | PostgreSQL |
| plus `OPD_PROJECT_PG_BIN=<folder with pg_ctl.exe>` | `start.bat` also starts the project-local cluster in `.opd\pgdata` on port 55432 |

`FULL_CODE\.env.example` lists the settings. Never commit `.env`. Generate a fresh
`OPD_SESSION_SECRET` for each machine.

Other settings:

| Variable | Default | Purpose |
|---|---|---|
| `OPD_API_PORT`, `OPD_FRONTEND_PORT` | 8000, 5173 | Ports |
| `OPD_ORIGINS` | the local frontend origins | Allowed browser origins |
| `OPD_TUNNEL_ORIGIN` | empty | See [DEPLOYMENT.md](DEPLOYMENT.md) |
| `OPD_DEMO_ENABLED` | 1 | Demo presets and accounts |
| `OPD_MODEL_DIR` | `FULL_CODE\ml\saved_models` | Model folder |

## 3. Optional: voice and document scanning

Manual entry and emergency assistance work without this step.

```bat
setup_intake.bat
```

This script:

1. installs `requirements\intake.txt` (faster-whisper, CTranslate2, PyAV, CUDA runtime wheels,
   OpenCV, PyMuPDF, pytesseract, psutil);
2. installs Tesseract OCR with `winget install -e --id UB-Mannheim.TesseractOCR` if it is not
   found (Windows may ask you to approve);
3. runs `scripts\setup\setup_intake.py`, which copies or downloads the OCR language data
   (English, Hindi, Telugu, orientation) to `..\.opd\tessdata` and downloads the speech model
   `mobiuslabsgmbh/faster-whisper-large-v3-turbo` (about 1.6 GB, once) into the Hugging Face cache;
4. runs `scripts.setup.bootstrap` again so the database is at the latest migration.

At the end it prints whether document scanning and voice intake are ready. If either is not
ready, the rest of the application still works and the intake screen labels that option
"Unavailable — use manual entry".

| Variable | Default | Purpose |
|---|---|---|
| `OPD_WHISPER_MODEL` | `mobiuslabsgmbh/faster-whisper-large-v3-turbo` | Speech model name or local folder |
| `OPD_WHISPER_DEVICE` | `auto` | `auto`, `cuda` or `cpu` |
| `OPD_AI_WARMUP` | `1` | Load the speech model when the API starts |
| `OPD_TESSERACT_CMD` | found on PATH or `C:\Program Files\Tesseract-OCR` | Path to `tesseract.exe` |
| `OPD_TESSDATA` | `..\.opd\tessdata` | OCR language data folder |

The browser needs **localhost or HTTPS** for microphone and camera access.

## 4. Optional: research environments

```bat
..\.venv\Scripts\python.exe -m pip install -r requirements\ensemble.txt
..\.venv\Scripts\python.exe -m pip install -r requirements\deep_learning.txt
..\.venv\Scripts\python.exe -m pip install -r requirements\emergency_study.txt
```

## 5. Undo the smart-intake migration

```bat
..\.venv\Scripts\python.exe -m alembic downgrade 0003
```

This drops the emergency-request, field-source and device-reading tables and the three new patient
columns. Back up first if they hold data you need.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| "Run setup.bat first." | `..\.venv` is missing. Run `setup.bat` |
| "Port 8000 is in use" | Stop the other process or set `OPD_API_PORT` in `.env` |
| "Expected the finalized Original Logistic Regression artifact" | `h1.joblib` is altered. Delete it and run `prepare_model.bat`, which rebuilds it and verifies the fingerprint |
| Voice option says "Unavailable" | Run `setup_intake.bat` and check its last lines |
| First recording takes about 6 s longer | Model loading. Keep `OPD_AI_WARMUP=1` |
| "The AI assistant is busy" | Three requests are already waiting. Wait or type the details |
| Telugu recognised as Hindi | Select Telugu before recording |
| Scan says "unreadable" | Blurred or handwritten. Retake in good light, or type the details |
| `UnicodeEncodeError` in console output | Run `set PYTHONIOENCODING=utf-8` first |
