@echo off
cd /d "%~dp0"
py -3 doctor.py demo\manifest.json --out demo_report --open
if errorlevel 1 pause
