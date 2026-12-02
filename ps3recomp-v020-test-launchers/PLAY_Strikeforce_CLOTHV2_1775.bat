@echo off
rem [TEST-SALEM] 1775 clothv2: LOG-ONLY cloth / LFQueue diagnostics (SPURS_CLOTHV2=1). No behaviour change.
rem Built WITHOUT the faces ARL fix (original rsx_vp_decompiler.c). Do not use while another copy is running.
setlocal
title [TEST-SALEM] Strikeforce 1775 clothv2
set "SF=%~dp0"
if "%SF:~-1%"=="\" set "SF=%SF:~0,-1%"
set "PS3_VFS_ROOT=%SF%\vfs\dev_bdvd"
set "PS3_HDD0_ROOT=%SF%\sfauto\state_clothv2\hdd0"
set "PS3_HDD1_ROOT=%SF%\sfauto\state_clothv2\hdd1"
set "PS3_GAMEDATA_ROOT=%SF%\sfauto\state_clothv2\gamedata"
set "PS3_DEV_FLASH=C:\Users\souds\Downloads\rpcs3-v0.0.40-19155-ec989781_win64_msvc\dev_flash"
set "PS3_TITLE=[TEST-SALEM] ps3recomp"
set "PS3_HLE_TOP=0"
set "SPURS_CLOTHV2=1"
set "SPU_INTERP_UNLIFTED=1"
set "SPU_INTERP_MISS=1"
set "SPURS_TASKSET_TRACE=1"
set "SPU_INTERP_STATS=1"
set "SPU_SIG_STATS=1"
set "VP_ATTRS=1"
set "OSK_AUTO_TEXT=Saud"
set "SF_PADMAP=%SF%\Strikeforce_buttons.ini"
set "ELF=C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf"
if not exist "%SF%\play_cwd" mkdir "%SF%\play_cwd"
if not exist "%SF%\play_logs" mkdir "%SF%\play_logs"
for %%D in ("%PS3_HDD0_ROOT%" "%PS3_HDD1_ROOT%" "%PS3_GAMEDATA_ROOT%") do if not exist "%%~D" mkdir "%%~D"
echo Starting [TEST-SALEM] Strikeforce 1775 clothv2... (close the game window to quit)
echo Logs: %SF%\play_logs\clothv2_1775_stdout.log / clothv2_1775_stderr.log
cd /d "%SF%\play_cwd"
"%SF%\sfauto\exe_copies\1775_clothv2\MyGameRecomp.exe" "%ELF%" 1>"%SF%\play_logs\clothv2_1775_stdout.log" 2>"%SF%\play_logs\clothv2_1775_stderr.log"
echo Game exited with code %ERRORLEVEL%.
endlocal
