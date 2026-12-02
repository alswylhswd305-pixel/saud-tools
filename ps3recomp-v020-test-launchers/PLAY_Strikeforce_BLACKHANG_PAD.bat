@echo off
setlocal
rem [TEST-SALEM] BLACKHANG 1786: LOG-ONLY build (sf-lc taskset/task lifecycle, SF_LFQ_LOG_MAX=0 + SPU queue watch, SF_ATRAC_LOG=1 frame hashes) per voicefreeze/blackhang_1817.md 4. No behaviour change.
title [TEST-SALEM] Strikeforce BLACKHANG 1786 PAD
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
set "PS3_SAMPLE=5"
set "SPU_PCSAMPLE=2"
set "PS3_FSLOG=1"
set "SF_LFQ_LOG_MAX=0"
set "SF_ATRAC_LOG=1"
set "ELF=C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf"
if not exist "%SF%\play_cwd" mkdir "%SF%\play_cwd"
if not exist "%SF%\play_logs" mkdir "%SF%\play_logs"
for /f %%t in ('powershell -NoProfile -Command "Get-Date -f yyyyMMdd-HHmmss"') do set "TS=%%t"
cd /d "%SF%\play_cwd"
"%SF%\sfauto\exe_copies\1786_blackhang\MyGameRecomp.exe" "%ELF%" 1>"%SF%\play_logs\blackhang1786_saud_%TS%_stdout.log" 2>"%SF%\play_logs\blackhang1786_saud_%TS%_stderr.log"
echo Game exited with code %ERRORLEVEL%.
endlocal
