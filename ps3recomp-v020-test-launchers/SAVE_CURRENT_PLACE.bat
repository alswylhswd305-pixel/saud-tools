@echo off
rem Test copy only: save the current player place of the newest [TEST-SALEM] window as the last place.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0sfauto\runs\save_place.ps1" -name "%1"
pause
