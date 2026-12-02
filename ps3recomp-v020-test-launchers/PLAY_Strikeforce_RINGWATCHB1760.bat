@echo off
rem [TEST-SALEM] 1760 ringwatch: env-only diagnostic (no rebuild) on exe_copies\1760_putinputs.
rem Modeled on PLAY_Strikeforce_PUTINPUTS1760.bat. Log-only watches for the mixer ring base:
rem   PPU_WVAL=0x11387580 (any lifted PPU store OF the bad value), PPU_WWATCH_MAX=0,
rem   RERUN B: base word EA is 0xDB8C94 (GET pc 0x06018 ea 0xDB8C80 -> LSA 0x2F300). PPU_WWATCH=DB8C94 + PPU_WW_GUARD=1; SPU_WATCHLSA=3C9C8 (index word).
rem   SPU_WATCHEA=11387580 (any DMA covering the bad window start), PUT_WATCH=11387860, SPU_PUTINPUTS=1.
rem Uses a copied state dir (state_ringwatch) and PAD_FILE; PAD_NO_XINPUT=1 so Saud's pad is not read.
setlocal
title [TEST-SALEM] Strikeforce 1760 ringwatch B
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
set "SPU_WATCHEA=11387580"
set "SPU_DMA_RANGE=11387860-11387980"
set "PS3RECOMP_SPU_PUT_WATCH=11387860"
set "SPU_PUTINPUTS=1"
set "SPU_WATCHLSA=3C9C8"
set "PPU_WWATCH=DB8C94"
set "PPU_WWATCH_LEN=0x20"
set "PPU_WW_GUARD=1"
set "PPU_WVAL=0x11387580"
set "PPU_WWATCH_MAX=0"
set "OSK_AUTO_TEXT=Saud"
set "SF_PADMAP=%SF%\Strikeforce_buttons.ini"
set "PAD_SCRIPT=15:0x0008"
set "PAD_FILE=%SF%\sfauto\ringwatch_work\pad.txt"
set "PAD_NO_XINPUT=1"
set "ELF=C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf"
if not exist "%SF%\play_cwd" mkdir "%SF%\play_cwd"
if not exist "%SF%\play_logs" mkdir "%SF%\play_logs"
echo Starting [TEST-SALEM] Strikeforce 1760 ringwatch B...
cd /d "%SF%\play_cwd"
"%SF%\sfauto\exe_copies\1760_putinputs\MyGameRecomp.exe" "%ELF%" 1>"%SF%\play_logs\ringwatchB1760_stdout.log" 2>"%SF%\play_logs\ringwatchB1760_stderr.log"
echo Game exited with code %ERRORLEVEL%.
endlocal
