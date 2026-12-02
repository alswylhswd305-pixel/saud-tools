@echo off
setlocal
rem [TEST-AUDIO] 1801 LWC: TEST COPY ONLY. = 1801 GAMMA + hybrid sys_lwcond (real wait once the title signals a cond; poll otherwise). SF_ATRAC_LOG=1 per-handle ATRAC log is ON in this launcher.
rem Off-switches (set before running): SF_LWCOND=0 (1800 poll), SF_LWCOND=2 (all real, 1792 style), SF_ATRAC_LOG=0 (no ATRAC log)
rem Gamma/1800 switches still work: TEX_GAMMA_OFF=1, POLY_OFFSET_OFF=1, SRGB_PACK_OFF=1, VP_BRANCH_BITS_OFF=1, SF_SHLOG=0.
rem Not launched by the builder; Saud's OK first.
title [TEST-AUDIO] Strikeforce LWC 1801
set "SF=%~dp0"
if "%SF:~-1%"=="\" set "SF=%SF:~0,-1%"
set "PS3_VFS_ROOT=%SF%\vfs\dev_bdvd"
set "PS3_HDD0_ROOT=%SF%\sfauto\state_ringwatch\hdd0"
set "PS3_HDD1_ROOT=%SF%\sfauto\state_ringwatch\hdd1"
set "PS3_GAMEDATA_ROOT=%SF%\sfauto\state_ringwatch\gamedata"
set "PS3_DEV_FLASH=C:\Users\souds\Downloads\rpcs3-v0.0.40-19155-ec989781_win64_msvc\dev_flash"
set "PS3_TITLE=[TEST-AUDIO] ps3recomp LWC 1801"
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
set "RSX_CENSUS=60,2"
if not defined SF_SHLOG set "SF_SHLOG=1"
if not defined SF_LWCOND set "SF_LWCOND=1"
if not defined SF_ATRAC_LOG set "SF_ATRAC_LOG=1"
set "ELF=C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf"
if not exist "%SF%\play_cwd" mkdir "%SF%\play_cwd"
if not exist "%SF%\play_logs" mkdir "%SF%\play_logs"
for /f %%t in ('powershell -NoProfile -Command "Get-Date -f yyyyMMdd-HHmmss"') do set "TS=%%t"
cd /d "%SF%\play_cwd"
"%SF%\sfauto\exe_copies\1801_lwc\MyGameRecomp.exe" "%ELF%" 1>"%SF%\play_logs\lwc1801_%TS%_stdout.log" 2>"%SF%\play_logs\lwc1801_%TS%_stderr.log"
echo Game exited with code %ERRORLEVEL%.
endlocal
