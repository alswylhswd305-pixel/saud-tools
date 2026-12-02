@echo off
cd /d "%~dp0"
set PY=%~dp0.venv\Scripts\python.exe
if not exist "%PY%" set PY=python
start "" http://127.0.0.1:5000
"%PY%" ai_eyes\app.py
