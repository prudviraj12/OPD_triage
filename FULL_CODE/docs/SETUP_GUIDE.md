# Smart intake – setup guide (Windows)

The smart-intake features are optional. Manual entry and emergency assistance work with the
normal setup alone. Voice intake and document scanning need the extra steps below.

All commands are for **Windows CMD**, run from the `FULL_CODE` folder.

## 1. Base application (if not already done)

```cmd
cd C:\Users\<you>\Desktop\OPD_triage\FULL_CODE
setup.bat
```

`setup.bat` installs `requirements.txt` (this now includes `python-multipart`, which FastAPI needs
for the upload endpoints), installs the frontend packages, applies the database migrations
(including `0004_smart_intake`) and seeds the demo users.

## 2. Voice and document scanning

```cmd
setup_intake.bat
```

This script:

1. installs `requirements-intake.txt` (faster-whisper, CTranslate2, PyAV, CUDA runtime wheels,
   OpenCV, PyMuPDF, pytesseract, psutil);
2. installs Tesseract OCR with `winget install -e --id UB-Mannheim.TesseractOCR` if it is not
   found (Windows may ask you to approve);
3. runs `scripts\setup_intake.py`, which copies or downloads the OCR language data
   (English, Hindi, Telugu, orientation) to `..\.opd\tessdata` and downloads the speech model
   `mobiuslabsgmbh/faster-whisper-large-v3-turbo` (about 1.6 GB, once) into the Hugging Face cache;
4. runs `scripts.bootstrap` again so the database is at the latest migration.

At the end it prints whether document scanning and voice intake are ready. If either is not
ready, the rest of the application still works and the intake screen labels that option
"Unavailable — use manual entry".

### GPU or CPU

The speech model uses an NVIDIA GPU when one is available (CUDA, `int8_float16`) and falls back
to the CPU (`int8`) otherwise. To force a device, add to `..\.env`:

```
OPD_WHISPER_DEVICE=cpu
```

Other optional settings:

| Variable | Default | Purpose |
|---|---|---|
| `OPD_WHISPER_MODEL` | `mobiuslabsgmbh/faster-whisper-large-v3-turbo` | Speech model name or local folder |
| `OPD_WHISPER_DEVICE` | `auto` | `auto`, `cuda` or `cpu` |
| `OPD_AI_WARMUP` | `1` | Load the speech model when the API starts (avoids a slow first recording) |
| `OPD_TESSERACT_CMD` | found on PATH or `C:\Program Files\Tesseract-OCR` | Path to `tesseract.exe` |
| `OPD_TESSDATA` | `..\.opd\tessdata` | OCR language data folder |

## 3. Start

```cmd
start.bat
```

Open the dashboard at http://127.0.0.1:5173. The patient check-in screen is at
http://127.0.0.1:5173/patient.

The browser needs **localhost or HTTPS** for microphone and camera access. Opening the app from
another computer by IP address over plain HTTP disables voice and camera (the screen says so);
file upload and manual entry still work.

## 4. Tests

```cmd
rem Backend, fast (no AI models)
..\.venv\Scripts\python.exe -m pytest -q -m "not real_ai"

rem Backend including real speech and OCR inference
set PYTHONIOENCODING=utf-8
..\.venv\Scripts\python.exe -m pytest -q

rem Frontend unit tests and type-checked production build
npm --prefix frontend test
npm --prefix frontend run build

rem Browser tests (Chrome; uses a temporary SQLite database on ports 8001/5174)
cd frontend
npx playwright test
cd ..
```

## 5. Measure performance on your machine

```cmd
set PYTHONIOENCODING=utf-8
..\.venv\Scripts\python.exe -m scripts.benchmark_intake
..\.venv\Scripts\python.exe -m scripts.benchmark_intake --cpu
```

Results are written to `..\.opd\benchmarks\intake.json` and `intake-cpu.json`.

## 6. Undo the database change

Migration `0004_smart_intake` is reversible:

```cmd
..\.venv\Scripts\python.exe -m alembic downgrade 0003
```

This drops the emergency-request, field-source and device-reading tables and the three new
patient columns (date of birth, identity status, merged-into). Take a backup first if those
tables hold data you need.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Voice option says "Unavailable" | Run `setup_intake.bat`; check its last lines. |
| First recording takes ~6 s longer | Model loading. Keep `OPD_AI_WARMUP=1`. |
| "The AI assistant is busy" | Three requests are already waiting. Wait or type the details. |
| Telugu recognised as Hindi | Automatic detection is weak for Telugu. Select Telugu before recording. |
| Scan says "unreadable" | Blurred or handwritten. Retake in good light, flat, or type the details. |
| `UnicodeEncodeError` in test output | Run `set PYTHONIOENCODING=utf-8` first. |
