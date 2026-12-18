@echo off
setlocal
cd /d "%~dp0"
"..\.venv\Scripts\python.exe" -m pytest -q || exit /b 1
call npm.cmd --prefix frontend test || exit /b 1
call npm.cmd --prefix frontend run build || exit /b 1
if /i "%~1"=="--browser" "..\.venv\Scripts\python.exe" -m scripts.testing.browser_tests
