@echo off
setlocal
cd /d "%~dp0"
if not exist "..\.venv\Scripts\python.exe" (echo Run setup.bat first. & exit /b 1)
rem Rebuild ml\saved_models\h1.joblib (kept only if it matches the pinned SHA-256; never overwrites)
"..\.venv\Scripts\python.exe" -m ml.h1 reproduce || exit /b 1
rem Rebuild the historical August 1-26 checkpoint used by evaluate_models.bat
"..\.venv\Scripts\python.exe" -m ml.experiments.ensemble.checkpoints || exit /b 1
echo Models ready.
