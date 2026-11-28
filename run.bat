@echo off
REM Run without Docker on Windows. Set PORT=80 for http://troyreece (needs the hosts entry and an Administrator prompt).
cd /d "%~dp0"
if not exist .venv ( python -m venv .venv )
call .venv\Scripts\activate
pip install --quiet -r requirements.txt
python -m app.cli bootstrap
if "%PORT%"=="" set PORT=8000
uvicorn app.main:app --host 0.0.0.0 --port %PORT%
