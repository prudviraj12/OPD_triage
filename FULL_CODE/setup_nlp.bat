@echo off
setlocal
cd /d "%~dp0"
if not exist "..\.venv\Scripts\python.exe" (echo Run setup.bat first. & exit /b 1)
"..\.venv\Scripts\python.exe" -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu || exit /b 1
"..\.venv\Scripts\python.exe" -m pip install transformers==4.56.2 || exit /b 1
"..\.venv\Scripts\python.exe" -m scripts.setup.download_nlp || exit /b 1
echo Set OPD_NLP_PATH=.opd/nlp in .env and restart the app to activate local Transformers.
