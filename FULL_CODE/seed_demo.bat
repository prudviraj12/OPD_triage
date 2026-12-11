@echo off
setlocal
cd /d "%~dp0"
"..\.venv\Scripts\python.exe" -m alembic upgrade head || exit /b 1
"..\.venv\Scripts\python.exe" -m backend.app.demo.seed %*
