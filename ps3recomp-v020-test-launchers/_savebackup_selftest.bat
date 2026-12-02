@echo off
set "SF=%~dp0"
if "%SF:~-1%"=="\" set "SF=%SF:~0,-1%"
if not defined PS3_GAMEDATA_ROOT set "PS3_GAMEDATA_ROOT=%SF%\sfauto\state_ringwatch\gamedata"
set "TS=SELFTEST"
if exist "%PS3_GAMEDATA_ROOT%\dev_hdd0\home\00000001\savedata" xcopy "%PS3_GAMEDATA_ROOT%\dev_hdd0\home\00000001\savedata" "%SF%\sfauto\save_backups\auto_%TS%\savedata\" /E /I /Q /Y >nul
