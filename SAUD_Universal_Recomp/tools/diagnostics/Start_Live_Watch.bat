@echo off
cd /d "%~dp0"
where py >nul 2>nul || (echo Python 3.10+ with Windows launcher is required. & pause & exit /b 1)
if not exist inbox mkdir inbox
if not exist reports mkdir reports
if not exist reports\index.html echo ^<html^>Waiting for first capture...^</html^> > reports\index.html
start "" "%~dp0reports\index.html"
:restart
py -3 radar.py watch --inbox inbox --out reports
if not errorlevel 1 exit /b 0
echo Watcher exited with an error. Retrying in 5 seconds. Close this window to stop.
timeout /t 5 /nobreak >nul
goto restart
