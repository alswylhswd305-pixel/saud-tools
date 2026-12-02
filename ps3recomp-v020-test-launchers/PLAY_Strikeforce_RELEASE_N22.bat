@echo off
setlocal
rem ===========================================================================================================
rem SAUD native PC port -- Dynasty Warriors: Strikeforce (BLUS30471) -- RELEASE launcher (2026-11-29)
rem Executable: sfauto\exe_copies\native_n22 (MD5 524B5135): n19 + SDL3 pads + native 4K render scale + shader-constant buffer;
rem   0 interpreter hand-offs (SPU and PPU) on the automated village + crowd route, crowd ~60 fps, audio verified.
rem Difference to PLAY_Strikeforce_NATIVE_N19.bat: diagnostics OFF (no frame log, no perf counters, no HLE/fs/atrac/voice
rem logs, no RSX census, no SPU interpreter statistics or capture, no automated-test pad file). Game behaviour switches are
rem the same. The interpreter stays available ONLY as a safety net (SPU_INTERP_*); it was not used in the measured session.
rem Save: the player's own save (sfauto\state_ringwatch\gamedata); a backup copy is made before every launch.
rem ===========================================================================================================
title Dynasty Warriors: Strikeforce -- SAUD native PC edition (release, n22, native 4K)
set "SF=%~dp0"
if "%SF:~-1%"=="\" set "SF=%SF:~0,-1%"
set "PS3_VFS_ROOT=%SF%\vfs\dev_bdvd"
set "PS3_HDD0_ROOT=%SF%\sfauto\state_ringwatch\hdd0"
set "PS3_HDD1_ROOT=%SF%\sfauto\state_ringwatch\hdd1"
if not defined PS3_GAMEDATA_ROOT set "PS3_GAMEDATA_ROOT=%SF%\sfauto\state_ringwatch\gamedata"
rem system fonts/firmware files read from the local RPCS3 folder (not copied into the port; see release notes)
set "PS3_DEV_FLASH=C:\Users\souds\Downloads\rpcs3-v0.0.40-19155-ec989781_win64_msvc\dev_flash"
set "PS3_TITLE=Dynasty Warriors: Strikeforce (SAUD native PC port)"
set "PS3_HLE_TOP=0"
set "SPU_INTERP_UNLIFTED=1"
set "SPU_INTERP_MISS=1"
set "OSK_AUTO_TEXT=Saud"
set "SF_PADMAP=%SF%\Strikeforce_buttons.ini"
set "SF_SPURSFIX=1"
set "SF_GATEFIX=1"
set "SF_HIDPI=1"
if not defined SF_RENDER_SCALE set "SF_RENDER_SCALE=3"
set "FPS_CAP=0"
if not defined SF_SHADERCACHE_DIR set "SF_SHADERCACHE_DIR=%SF%\sfauto\shadercache_shared"
if not defined SF_ATTR1_SCOPED set "SF_ATTR1_SCOPED=1"
set "SF_SHLOG=0"
set "SF_GPUTIME_OFF=1"
set "PACE_LOG_OFF=1"
set "FRAMELOG_THREADS=0"
set "ELF=C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf"
if not exist "%SF%\play_cwd" mkdir "%SF%\play_cwd"
if not exist "%SF%\play_logs" mkdir "%SF%\play_logs"
for /f %%t in ('powershell -NoProfile -Command "Get-Date -f yyyyMMdd-HHmmss"') do set "TS=%%t"
rem automated verification only: a frame log is written when FRAMELOG=1 is set from outside (off for players)
if defined FRAMELOG set "FRAMELOG_FILE=%SF%\play_logs\release_n22_%TS%_frames.csv"
rem [save-protect] copy the save before every launch (nothing is ever deleted; ~0.4 MB each)
if exist "%PS3_GAMEDATA_ROOT%\dev_hdd0\home\00000001\savedata" xcopy "%PS3_GAMEDATA_ROOT%\dev_hdd0\home\00000001\savedata" "%SF%\sfauto\save_backups\auto_%TS%\savedata\" /E /I /Q /Y >nul
cd /d "%SF%\play_cwd"
"%SF%\sfauto\exe_copies\native_n22\MyGameRecomp.exe" "%ELF%" 1>"%SF%\play_logs\release_n22_%TS%_stdout.log" 2>"%SF%\play_logs\release_n22_%TS%_stderr.log"
echo Game exited with code %ERRORLEVEL%.
endlocal
