@echo off
cd /d "%~dp0"
py -3 doctor.py --out output --open
if errorlevel 1 pause
