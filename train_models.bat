@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="" (
    if not exist "data\demo\patients.csv" ".venv\Scripts\python.exe" -m ml.generate || exit /b 1
    ".venv\Scripts\python.exe" -m ml.train --source synthetic
) else (
    ".venv\Scripts\python.exe" -m ml.train %*
)
