@echo off
rem One-click launcher (Windows): creates a virtual environment on first run, installs requirements, opens the GUI.
cd /d "%~dp0"
if not exist .venv ( python -m venv .venv && .venv\Scripts\pip install -q -r requirements.txt )
.venv\Scripts\python testscope_app.py %*
