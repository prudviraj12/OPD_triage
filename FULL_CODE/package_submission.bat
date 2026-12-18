@echo off
setlocal
cd /d "%~dp0"
"..\.venv\Scripts\python.exe" -m scripts.submission.package_h1 %*
exit /b %errorlevel%
