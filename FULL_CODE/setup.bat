@echo off
setlocal
cd /d "%~dp0"
if not exist "..\.venv\Scripts\python.exe" (
    where py >nul 2>nul
    if errorlevel 1 (
        python -m venv ..\.venv || exit /b 1
    ) else (
        py -3.12 -m venv ..\.venv || python -m venv ..\.venv || exit /b 1
    )
)
"..\.venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || exit /b 1
where npm.cmd >nul 2>nul || (echo Install Node.js with npm first. & exit /b 1)
call npm.cmd --prefix frontend ci --no-fund || exit /b 1
"..\.venv\Scripts\python.exe" -m scripts.setup.bootstrap %* || exit /b 1
echo Run start.bat to open the local application.
