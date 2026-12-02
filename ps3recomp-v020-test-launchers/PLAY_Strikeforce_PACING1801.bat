@echo off
setlocal
rem [TEST-SALEM] 1801 PACING: TEST COPY ONLY. = 1800 SHADOW + frame pacing (59.94 Hz QPC vblank clock, FPS_CAP, honest titlebar FPS). Off-switches: PACE_CLOCK_OFF=1 (old 16 ms clock), FPS_CAP=0 (no cap; any number e.g. 30/60/90/120), FPS_TITLE_OLD=1 (old FPS counter), PACE_LOG_OFF=1. 1800 switches kept: VP_BRANCH_BITS_OFF, SRGB_PACK_OFF, POLY_OFFSET_OFF. Not launched by the builder.
title [TEST-SALEM] Strikeforce PACING 1801
set "SF=%~dp0"
if "%SF:~-1%"=="\" set "SF=%SF:~0,-1%"
set "PS3_VFS_ROOT=%SF%\vfs\dev_bdvd"
set "PS3_HDD0_ROOT=%SF%\sfauto\state_ringwatch\hdd0"
set "PS3_HDD1_ROOT=%SF%\sfauto\state_ringwatch\hdd1"
set "PS3_GAMEDATA_ROOT=%SF%\sfauto\state_ringwatch\gamedata"
set "PS3_DEV_FLASH=C:\Users\souds\Downloads\rpcs3-v0.0.40-19155-ec989781_win64_msvc\dev_flash"
set "PS3_TITLE=[TEST-SALEM] ps3recomp"
set "PS3_HLE_TOP=0"
set "SPU_INTERP_UNLIFTED=1"
set "SPU_INTERP_MISS=1"
set "OSK_AUTO_TEXT=Saud"
set "SF_PADMAP=%SF%\Strikeforce_buttons.ini"
set "PAD_FILE=%SF%\sfauto\ringwatch_work\pad.txt"
set "SF_HLE_LRLOG=1"
set "SF_HLE_LRLOG_DUMP=5"
set "PS3_FSLOG=1"
set "SF_SPURSFIX=1"
set "SF_GATEFIX=1"
set "SF_HIDPI=1"
set "D3D12_DROP_STATS_EVERY=300"
rem FPS_CAP: 0 = no cap (default in this launcher). Test 02:43-02:46: a cap of 60 on the frame-clock thread became the clock itself
rem (300/300 presents waited ~15.6 ms each in menus) and stalls the FIFO drain, so it is OFF here. Any number works (30/60/90/120).
set "FPS_CAP=0"
set "RSX_CENSUS=60,2"
set "ELF=C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf"
if not exist "%SF%\play_cwd" mkdir "%SF%\play_cwd"
if not exist "%SF%\play_logs" mkdir "%SF%\play_logs"
for /f %%t in ('powershell -NoProfile -Command "Get-Date -f yyyyMMdd-HHmmss"') do set "TS=%%t"
cd /d "%SF%\play_cwd"
"%SF%\sfauto\exe_copies\1801_pacing\MyGameRecomp.exe" "%ELF%" 1>"%SF%\play_logs\pacing1801_%TS%_stdout.log" 2>"%SF%\play_logs\pacing1801_%TS%_stderr.log"
echo Game exited with code %ERRORLEVEL%.
endlocal

