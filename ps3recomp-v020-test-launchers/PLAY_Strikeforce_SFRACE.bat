@echo off
setlocal
rem [TEST-SALEM] SF-RACE 1786: 1786 voicediag + SF-RACE LOG-ONLY ring (race_run_spec.md). No behaviour change.
rem SF_HLE_LRLOG: every HLE import once per (NID,LR) with our return value + counts every 20 s.
rem SF_VOICE_MON: read-only diff of the game's voice tables every 2 ms. SF_WW_RANGES: who writes them.
title [TEST-SALEM] Strikeforce SFRACE 1786
set "SF=%~dp0"
if "%SF:~-1%"=="\" set "SF=%SF:~0,-1%"
set "PS3_VFS_ROOT=%SF%\vfs\dev_bdvd"
set "PS3_HDD0_ROOT=%SF%\sfauto\state_sfrace\hdd0"
set "PS3_HDD1_ROOT=%SF%\sfauto\state_sfrace\hdd1"
set "PS3_GAMEDATA_ROOT=%SF%\sfauto\state_sfrace\gamedata"
set "PS3_DEV_FLASH=C:\Users\souds\Downloads\rpcs3-v0.0.40-19155-ec989781_win64_msvc\dev_flash"
set "PS3_TITLE=[TEST-SALEM] ps3recomp"
set "PS3_HLE_TOP=0"
set "SPU_INTERP_UNLIFTED=1"
set "SPU_INTERP_MISS=1"
set "OSK_AUTO_TEXT=Saud"
set "SF_PADMAP=%SF%\Strikeforce_buttons.ini"
set "PAD_SCRIPT=15:0x0008"
set "PAD_FILE=%SF%\sfauto\ringwatch_work\pad.txt"
set "PAD_NO_XINPUT=1"
set "SF_HLE_LRLOG=1"
set "SF_HLE_LRLOG_DUMP=20"
set "SF_VOICE_MON=1"
set "SF_VOICE_MON_MS=2"
rem PPU_WWATCH only to route lifted stores/atomics through the watched path (inline stores off); legacy printer capped at 1 line.
set "PPU_WWATCH_MAX=1"
set "SF_RACE=1"
set "SF_RACE_IMG=391227015"
set "SF_RACE_RING=400000"
set "SF_RACE_LOG=%SF%\play_logs\sfrace_%%PID%%.log"
set "SF_WW_RANGES=11103990:330F0,11136A80:67600,111A1780:880"
set "SF_WW_MAX=0"
set "SF_WW_TO_RACE=1"
rem PPU_WWATCH window must cover the SF_WW_RANGES (inline-store gate); legacy printer capped at 1 line.
set "PPU_WWATCH=11103980"
set "PPU_WWATCH_LEN=0x9E700"
set "SPU_DUMP_OVL=%SF%\play_logs\ovl_sfrace,0x2FE90"
set "SPU_CALLTRACE=1"
set "PS3_FSLOG=1"
set "ELF=C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf"
if not exist "%SF%\play_cwd" mkdir "%SF%\play_cwd"
if not exist "%SF%\play_logs" mkdir "%SF%\play_logs"
if not exist "%SF%\play_logs\ovl_sfrace" mkdir "%SF%\play_logs\ovl_sfrace"
for /f %%t in ('powershell -NoProfile -Command "Get-Date -f yyyyMMdd-HHmmss"') do set "TS=%%t"
cd /d "%SF%\play_cwd"
"%SF%\sfauto\exe_copies\1786_sfrace\MyGameRecomp.exe" "%ELF%" 1>"%SF%\play_logs\sfrace1786_%TS%_stdout.log" 2>"%SF%\play_logs\sfrace1786_%TS%_stderr.log"
echo Game exited with code %ERRORLEVEL%.
endlocal
