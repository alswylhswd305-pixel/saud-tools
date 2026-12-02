@echo off
rem [TEST-SALEM] 1760 putinputs: log-only LS inputs for mixer 4KB PUTs at 0x0A70C/0x0A3A0.
rem Same bits as PUTWATCH1750 plus SPU_PUTINPUTS=1. Do not use while another copy is running.
setlocal
title [TEST-SALEM] Strikeforce 1760 putinputs
set "SF=%~dp0"
if "%SF:~-1%"=="\" set "SF=%SF:~0,-1%"
set "PS3_VFS_ROOT=%SF%\vfs\dev_bdvd"
set "PS3_HDD0_ROOT=%SF%\sfauto\state\hdd0"
set "PS3_HDD1_ROOT=%SF%\sfauto\state\hdd1"
set "PS3_GAMEDATA_ROOT=%SF%\sfauto\state\gamedata"
set "PS3_DEV_FLASH=C:\Users\souds\Downloads\rpcs3-v0.0.40-19155-ec989781_win64_msvc\dev_flash"
set "PS3_HLE_TOP=0"
set "SPU_INTERP_UNLIFTED=1"
set "SPU_INTERP_MISS=1"
set "SPU_CALLTRACE=1"
set "SPU_WATCHEA=11387860"
set "SPU_WATCHEA_EVERY=1"
set "SPU_DMA_RANGE=11387860-11387980"
set "PS3RECOMP_SPU_PUT_WATCH=11387860"
set "SPU_PUTINPUTS=1"
set "OSK_AUTO_TEXT=Saud"
set "SF_PADMAP=%SF%\Strikeforce_buttons.ini"
set "ELF=C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf"
if not exist "%SF%\play_cwd" mkdir "%SF%\play_cwd"
if not exist "%SF%\play_logs" mkdir "%SF%\play_logs"
for %%D in ("%PS3_HDD0_ROOT%" "%PS3_HDD1_ROOT%" "%PS3_GAMEDATA_ROOT%") do if not exist "%%~D" mkdir "%%~D"
echo Starting [TEST-SALEM] Strikeforce 1760 putinputs... (close the game window to quit)
echo Logs: %SF%\play_logs\putinputs1760_stdout.log / putinputs1760_stderr.log
cd /d "%SF%\play_cwd"
"%SF%\sfauto\exe_copies\1760_putinputs\MyGameRecomp.exe" "%ELF%" 1>"%SF%\play_logs\putinputs1760_stdout.log" 2>"%SF%\play_logs\putinputs1760_stderr.log"
echo Game exited with code %ERRORLEVEL%.
endlocal