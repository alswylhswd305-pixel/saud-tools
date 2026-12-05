@echo off
cd /d "%~dp0"
py -3 radar.py compare demo\training.reference.json demo\training.current.json --out reports\demo
if errorlevel 1 (pause & exit /b 1)
start "" "%~dp0reports\demo\index.html"
