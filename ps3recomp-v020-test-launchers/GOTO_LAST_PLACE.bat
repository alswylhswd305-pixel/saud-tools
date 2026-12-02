@echo off
rem Test copy only: step-teleport the newest [TEST-SALEM] game window to the last saved place.
rem Usage: GOTO_LAST_PLACE.bat            (last place)
rem        GOTO_LAST_PLACE.bat snow_gate  (a named place)
rem        GOTO_LAST_PLACE.bat save [name] (save the current place as last place)
set R=%~dp0sfauto\runs
if /I "%1"=="save" ( powershell -NoProfile -ExecutionPolicy Bypass -File "%R%\save_place.ps1" -name "%2" ) else (
 if "%1"=="" ( powershell -NoProfile -ExecutionPolicy Bypass -File "%R%\goto_last.ps1" ) else ( powershell -NoProfile -ExecutionPolicy Bypass -File "%R%\goto_last.ps1" -name "%1" ) )
pause
