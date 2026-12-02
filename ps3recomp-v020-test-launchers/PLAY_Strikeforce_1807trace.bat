@echo off
setlocal
rem [TEST-1807trace] TEST COPY ONLY. = tested 1805 + LOG-ONLY env-gated tracers. With SF_FSTRACE/SF_STUBHIT/SF_SHADOW_TRACE unset the behaviour is 1805.
rem Tracers: SF_FSTRACE=1 (cellFs*/sys_fs: guest+host path, ret, fd, bytes, LR), SF_STUBHIT=1 (every HLE import: count, first LR, args, ret; stubhit_table.tsv), SF_SHADOW_TRACE=1 (SHADOW_TRACE v1 lines).
rem Off-switches of 1805 stay valid: RSX1805_CTXDMA_OFF RSX1805_SHADE_OFF RSX1805_MRTBLEND_OFF RSX1805_FILL_OFF SF_MIXPACE_OFF SF_TIMERRES_OFF.
title [TEST-1807trace] Strikeforce 1807trace
set "SF=%~dp0"
if "%SF:~-1%"=="\" set "SF=%SF:~0,-1%"
set "PS3_VFS_ROOT=%SF%\vfs\dev_bdvd"
set "PS3_HDD0_ROOT=%SF%\sfauto\state_ringwatch\hdd0"
set "PS3_HDD1_ROOT=%SF%\sfauto\state_ringwatch\hdd1"
set "PS3_GAMEDATA_ROOT=%SF%\sfauto\state_ringwatch\gamedata"
set "PS3_DEV_FLASH=C:\Users\souds\Downloads\rpcs3-v0.0.40-19155-ec989781_win64_msvc\dev_flash"
set "PS3_TITLE=[TEST-1807trace] ps3recomp 1807trace"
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
set "FPS_CAP=0"
if not defined SF_SHLOG set "SF_SHLOG=1"
if not defined SF_LWCOND set "SF_LWCOND=1"
if not defined SF_ATRAC_LOG set "SF_ATRAC_LOG=0"
if not defined SF_FSTRACE set "SF_FSTRACE=1"
if not defined SF_STUBHIT set "SF_STUBHIT=1"
if not defined SF_SHADOW_TRACE set "SF_SHADOW_TRACE=1"
set "ELF=C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf"
if not exist "%SF%\play_cwd" mkdir "%SF%\play_cwd"
if not exist "%SF%\play_logs" mkdir "%SF%\play_logs"
for /f %%t in ('powershell -NoProfile -Command "Get-Date -f yyyyMMdd-HHmmss"') do set "TS=%%t"
cd /d "%SF%\play_cwd"
"%SF%\sfauto\exe_copies\1807trace\MyGameRecomp.exe" "%ELF%" 1>"%SF%\play_logs\b1807trace_%TS%_stdout.log" 2>"%SF%\play_logs\b1807trace_%TS%_stderr.log"
echo Game exited with code %ERRORLEVEL%.
endlocal
