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
where nvidia-smi >nul 2>nul
if not errorlevel 1 if /i not "%OPD_WHISPER_DEVICE%"=="cpu" (
    "..\.venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements\intake_cuda.txt || echo CUDA libraries unavailable. Use OPD_WHISPER_DEVICE=cpu if needed.
)
"..\.venv\Scripts\python.exe" -m scripts.setup.setup_intake || exit /b 1
echo Smart intake setup finished. Restart the app with start.bat.
