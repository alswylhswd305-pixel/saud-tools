@echo off
rem SAUD PS3 AutoConverter (console version: shows Python errors if the window does not open)
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -m saud.autoconv_gui
if errorlevel 1 pause
