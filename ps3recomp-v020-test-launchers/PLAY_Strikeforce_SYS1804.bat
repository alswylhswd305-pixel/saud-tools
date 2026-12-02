@echo off
setlocal
rem [TEST-SYS1804] 1804 SYS: TEST COPY ONLY. ONE build = 1803 scissor set + 1801 lwc + 1801 gamma + 1800 shadow + 1801_audio downmix + 1801/1802 pacing + 1804 movie/sail/system fixes.
rem Off-switches (=1 restores the older behaviour): 1803: SCISSOR_OFF ATTRMASK_OFF TEXCC_OFF VPXFORM_OFF CLIPRANGE_OFF WINOFS_OFF WINORIGIN_OFF VTXINV_OFF.
rem 1801_audio: SF_DOWNMIX_OLD=1. Pacing: PACE_CLOCK_OFF=1 FPS_TITLE_OLD=1 PACE_LOG_OFF=1 FLUSH_WAIT_OLD=1. lwc: SF_LWCOND=0/2. Gamma/1800: TEX_GAMMA_OFF POLY_OFFSET_OFF SRGB_PACK_OFF VP_BRANCH_BITS_OFF.
rem 1804: MOVIETEX_OFF SAILFIN_OFF AVSYNC_OFF CHMAP_OFF SAIL_SND_GATE_OFF (SAIL_SND_LEAD=blocks) SYS1804_COPYCTL_OFF SYS1804_NPCTX_OFF SYS1804_NPINV_OFF.
title [TEST-SYS1804] Strikeforce SYS 1804
set "SF=%~dp0"
if "%SF:~-1%"=="\" set "SF=%SF:~0,-1%"
set "PS3_VFS_ROOT=%SF%\vfs\dev_bdvd"
set "PS3_HDD0_ROOT=%SF%\sfauto\state_ringwatch\hdd0"
set "PS3_HDD1_ROOT=%SF%\sfauto\state_ringwatch\hdd1"
set "PS3_GAMEDATA_ROOT=%SF%\sfauto\state_ringwatch\gamedata"
set "PS3_DEV_FLASH=C:\Users\souds\Downloads\rpcs3-v0.0.40-19155-ec989781_win64_msvc\dev_flash"
set "PS3_TITLE=[TEST-SYS1804] ps3recomp SYS 1804"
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
set "ELF=C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf"
if not exist "%SF%\play_cwd" mkdir "%SF%\play_cwd"
if not exist "%SF%\play_logs" mkdir "%SF%\play_logs"
for /f %%t in ('powershell -NoProfile -Command "Get-Date -f yyyyMMdd-HHmmss"') do set "TS=%%t"
cd /d "%SF%\play_cwd"
"%SF%\sfauto\exe_copies\1804_sys\MyGameRecomp.exe" "%ELF%" 1>"%SF%\play_logs\sys1804_%TS%_stdout.log" 2>"%SF%\play_logs\sys1804_%TS%_stderr.log"
echo Game exited with code %ERRORLEVEL%.
endlocal
