@echo off
setlocal
rem [TEST-SALEM] 1760 run C (voice bitmap writer): env-only diagnostic on exe_copies\1760_faces_fix, PAD_NO_XINPUT=1.
rem PPU_WWATCH=111A2000 len 0x810 (bitmap 0x111A2000 + counts 0x111A2800), SPU_WATCHEA=111A2800, SPU_LS_WATCH 4 lines, PUT_WATCH+PUTINPUTS.
title [TEST-SALEM] Strikeforce 1760 runC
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
set "SPU_CALLTRACE=1"
set "SPU_WATCHEA=111A2800"
set "SPU_DMA_RANGE=11387860-11387980"
set "PS3RECOMP_SPU_PUT_WATCH=11387860"
set "SPU_PUTINPUTS=1"
set "SPU_LS_WATCH=0x13200,0x3CD40,0x3AFA0,0x2F750"
set "PPU_WWATCH=111A2000"
set "PPU_WWATCH_LEN=0x810"
set "PPU_WWATCH_MAX=0"
set "OSK_AUTO_TEXT=Saud"
set "SF_PADMAP=%SF%\Strikeforce_buttons.ini"
set "PAD_SCRIPT=15:0x0008"
set "PAD_FILE=%SF%\sfauto\ringwatch_work\pad.txt"
set "PAD_NO_XINPUT=1"
set "ELF=C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf"
if not exist "%SF%\play_cwd" mkdir "%SF%\play_cwd"
if not exist "%SF%\play_logs" mkdir "%SF%\play_logs"
echo Starting [TEST-SALEM] Strikeforce 1760 runC...
cd /d "%SF%\play_cwd"
"%SF%\sfauto\exe_copies\1760_faces_fix\MyGameRecomp.exe" "%ELF%" 1>"%SF%\play_logs\runC1760_stdout.log" 2>"%SF%\play_logs\runC1760_stderr.log"
echo Game exited with code %ERRORLEVEL%.
endlocal
