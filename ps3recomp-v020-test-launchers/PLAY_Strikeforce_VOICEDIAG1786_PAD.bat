@echo off
setlocal
rem [TEST-SALEM] VOICEDIAG 1786 PAD (Saud plays with his controller, sound on): build 1785 + LOG-ONLY diagnostics (no behaviour change).
rem SF_HLE_LRLOG: every HLE import once per (NID,LR) with our return value + counts every 20 s.
rem SF_VOICE_MON: read-only diff of the game's voice tables every 2 ms. SF_WW_RANGES: who writes them.
title [TEST-SALEM] Strikeforce VOICEDIAG 1786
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
set "SF_HLE_LRLOG_DUMP=20"
set "SF_VOICE_MON=1"
set "SF_VOICE_MON_MS=2"
set "SF_WW_RANGES=1119E080:B4,1119E580:B4,111AA880:B4,111EED80:B4,111A1780:880"
set "SF_WW_MAX=4000000"
rem PPU_WWATCH only to route lifted stores/atomics through the watched path (inline stores off); legacy printer capped at 1 line.
set "PPU_WWATCH=1119E080"
set "PPU_WWATCH_LEN=0x50E00"
set "PPU_WWATCH_MAX=1"
set "ELF=C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf"
if not exist "%SF%\play_cwd" mkdir "%SF%\play_cwd"
if not exist "%SF%\play_logs" mkdir "%SF%\play_logs"
for /f %%t in ('powershell -NoProfile -Command "Get-Date -f yyyyMMdd-HHmmss"') do set "TS=%%t"
cd /d "%SF%\play_cwd"
"%SF%\sfauto\exe_copies\1786_voicediag\MyGameRecomp.exe" "%ELF%" 1>"%SF%\play_logs\voicediag1786_saud_%TS%_stdout.log" 2>"%SF%\play_logs\voicediag1786_saud_%TS%_stderr.log"
echo Game exited with code %ERRORLEVEL%.
endlocal
