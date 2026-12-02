@echo off
setlocal
rem [TEST-SALEM] 1792_stubs PAD: TEST COPY ONLY, real controller. Separate state, not state_ringwatch. Saud OK 21:18.
title [TEST-SALEM] Strikeforce STUBS 1792 PAD
set "SF=%~dp0"
if "%SF:~-1%"=="\" set "SF=%SF:~0,-1%"
set "PS3_VFS_ROOT=%SF%\vfs\dev_bdvd"
set "PS3_HDD0_ROOT=%SF%\sfauto\state_stubs1792_pad\hdd0"
set "PS3_HDD1_ROOT=%SF%\sfauto\state_stubs1792_pad\hdd1"
set "PS3_GAMEDATA_ROOT=%SF%\sfauto\state_stubs1792_pad\gamedata"
set "PS3_DEV_FLASH=C:\Users\souds\Downloads\rpcs3-v0.0.40-19155-ec989781_win64_msvc\dev_flash"
set "PS3_TITLE=[TEST-SALEM] ps3recomp"
set "PS3_HLE_TOP=0"
set "SPU_INTERP_UNLIFTED=1"
set "SPU_INTERP_MISS=1"
set "OSK_AUTO_TEXT=Saud"
set "SF_PADMAP=%SF%\Strikeforce_buttons.ini"
rem No PAD_FILE / PAD_SCRIPT — real pad only. Do not skip cutscenes.
set "SF_HLE_LRLOG=1"
set "SF_HLE_LRLOG_DUMP=5"
set "PS3_FSLOG=1"
set "SF_SPURSFIX=1"
if not defined SF_LWCOND set "SF_LWCOND=1"
set "ELF=C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf"
if not exist "%SF%\play_cwd" mkdir "%SF%\play_cwd"
if not exist "%SF%\play_logs" mkdir "%SF%\play_logs"
if not exist "%SF%\sfauto\state_stubs1792_pad\hdd0" mkdir "%SF%\sfauto\state_stubs1792_pad\hdd0"
if not exist "%SF%\sfauto\state_stubs1792_pad\hdd1" mkdir "%SF%\sfauto\state_stubs1792_pad\hdd1"
if not exist "%SF%\sfauto\state_stubs1792_pad\gamedata" mkdir "%SF%\sfauto\state_stubs1792_pad\gamedata"
for /f %%t in ('powershell -NoProfile -Command "Get-Date -f yyyyMMdd-HHmmss"') do set "TS=%%t"
cd /d "%SF%\play_cwd"
"%SF%\sfauto\exe_copies\1792_stubs\MyGameRecomp.exe" "%ELF%" 1>"%SF%\play_logs\stubs1792pad_%TS%_stdout.log" 2>"%SF%\play_logs\stubs1792pad_%TS%_stderr.log"
echo Game exited with code %ERRORLEVEL%.
endlocal
