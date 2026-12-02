@echo off
setlocal
rem [TEST-SALEM] 1794 HIDPI BLACKDIAG: LOG-ONLY copy of PLAY_Strikeforce_HIDPI1794_PAD.bat (same exe, same settings) + D3D12_DROP_STATS_EVERY=300 + NV3089_GATE. TEST COPY ONLY. Saud OK t2018u 22:45. Original line follows:
rem = 1793 gatefix + SF_HIDPI=1 (DPI-aware borderless window, exact x3 point-scaled present). Esc closes. Saud OK 22:07 (option A).
title [TEST-SALEM] Strikeforce HIDPI 1794 BLACKDIAG (Saud plays)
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
rem --- log-only diagnostics (no behaviour change) ---
set "D3D12_DROP_STATS_EVERY=300"
rem CLEAR_RGB=r,g,b (floats 0..1, rsx_d3d12_backend.c:6881-6887): magenta clear test, Saud OK widget 22:5x
set "CLEAR_RGB=1,0,1"
set "NV3089_GATE=%SF%\sfauto\stage3_freeze\blackdiag\NV3089_GATE.on"
if exist "%NV3089_GATE%" del "%NV3089_GATE%"
set "ELF=C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf"
if not exist "%SF%\play_cwd" mkdir "%SF%\play_cwd"
if not exist "%SF%\play_logs" mkdir "%SF%\play_logs"
for /f %%t in ('powershell -NoProfile -Command "Get-Date -f yyyyMMdd-HHmmss"') do set "TS=%%t"
cd /d "%SF%\play_cwd"
"%SF%\sfauto\exe_copies\1794_hidpi\MyGameRecomp.exe" "%ELF%" 1>"%SF%\play_logs\blackdiag1794_%TS%_stdout.log" 2>"%SF%\play_logs\blackdiag1794_%TS%_stderr.log"
echo Game exited with code %ERRORLEVEL%.
endlocal
