@echo off
rem Strikeforce DIAG 1785: SAME game build as PLAY_Strikeforce.bat (1785) (no code change). Adds an env-only, log-only watch
rem on the sound-instance state bytes (0x1119E080, 180 instances) so we can see WHO starts the sound storm
rem right before the snow-gate freeze. Play exactly like before: start the mission and walk to the snow gate.
rem Uses your normal saves (sfauto\state). Close the window when it freezes (or after the gate if it does not).
setlocal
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
set "OSK_AUTO_TEXT=Saud"
set "SF_PADMAP=%SF%\Strikeforce_buttons.ini"
set "PS3_TITLE=[DIAG-1785] ps3recomp"
set "PPU_WWATCH=1119E080"
set "PPU_WWATCH_LEN=0xC0"
set "PPU_WWATCH_MAX=0"
set "ELF=C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf"
if not exist "%SF%\play_cwd" mkdir "%SF%\play_cwd"
if not exist "%SF%\play_logs" mkdir "%SF%\play_logs"
echo Starting Strikeforce DIAG 1785... logs: %SF%\play_logs\mixdiag1785_stderr.log
cd /d "%SF%\play_cwd"
"%SF%\sfauto\exe_copies\1785_mixfix\MyGameRecomp.exe" "%ELF%" 1>"%SF%\play_logs\mixdiag1785_stdout.log" 2>"%SF%\play_logs\mixdiag1785_stderr.log"
echo Game exited with code %ERRORLEVEL%.
endlocal

