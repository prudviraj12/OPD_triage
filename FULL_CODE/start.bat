@echo off
setlocal
cd /d "%~dp0"
if not exist "..\.venv\Scripts\python.exe" (
    echo Run setup.bat first.
    exit /b 1
)
"..\.venv\Scripts\python.exe" -c "import dotenv" || (echo Run setup.bat first. & exit /b 1)
"..\.venv\Scripts\python.exe" -m scripts.deployment.start
