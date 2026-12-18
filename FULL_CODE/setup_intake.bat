@echo off
rem Optional AI-assisted intake: voice (faster-whisper) and document scanning (Tesseract).
rem Manual entry and emergency assistance do not need this step.
setlocal
cd /d "%~dp0"
if not exist "..\.venv\Scripts\python.exe" (
    echo Run setup.bat first.
    exit /b 1
)
"..\.venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || exit /b 1
"..\.venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements\intake.txt || exit /b 1
where tesseract >nul 2>nul
if errorlevel 1 if not exist "C:\Program Files\Tesseract-OCR\tesseract.exe" (
    echo Tesseract OCR not found. Installing with winget ^(you may be asked to approve^)...
    winget install -e --id UB-Mannheim.TesseractOCR --accept-package-agreements --accept-source-agreements
)
"..\.venv\Scripts\python.exe" -m scripts.setup.setup_intake || exit /b 1
"..\.venv\Scripts\python.exe" -m scripts.setup.bootstrap || exit /b 1
echo Smart intake setup finished. Start the app with start.bat.
