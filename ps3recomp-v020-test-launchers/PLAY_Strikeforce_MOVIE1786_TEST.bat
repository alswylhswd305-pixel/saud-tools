@echo off
setlocal
rem [TEST-SALEM] MOVIE 1786 v5 test: build 1785 + own cellSail/cellPamf movie player (strikeforce_movie.inc). Sound ON (Saud asked to hear it).
rem Separate launcher; PLAY_Strikeforce.bat is NOT changed. Own state copy (sfauto\state_movie1786).
title [TEST-SALEM] Strikeforce MOVIE1786
set "SF=%~dp0"
if "%SF:~-1%"=="\" set "SF=%SF:~0,-1%"
set "PS3_VFS_ROOT=%SF%\vfs\dev_bdvd"
set "PS3_HDD0_ROOT=%SF%\sfauto\state_movie1786\hdd0"
set "PS3_HDD1_ROOT=%SF%\sfauto\state_movie1786\hdd1"
set "PS3_GAMEDATA_ROOT=%SF%\sfauto\state_movie1786\gamedata"
set "PS3_DEV_FLASH=C:\Users\souds\Downloads\rpcs3-v0.0.40-19155-ec989781_win64_msvc\dev_flash"
set "PS3_TITLE=[TEST-SALEM] ps3recomp"
set "PS3_HLE_TOP=0"
set "SPU_INTERP_UNLIFTED=1"
set "SPU_INTERP_MISS=1"
set "OSK_AUTO_TEXT=Saud"
set "SF_PADMAP=%SF%\Strikeforce_buttons.ini"
set "PAD_FILE=%SF%\sfauto\movie1786\pad.txt"
set "PAD_NO_XINPUT=1"
set "SF_MOVIE_LOG=1"
set "SF_MOVIE_DUMP=%SF%\sfauto\movie1786\dump_v5"
set "ELF=C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf"
if not exist "%SF%\play_cwd" mkdir "%SF%\play_cwd"
if not exist "%SF%\play_logs" mkdir "%SF%\play_logs"
for /f %%t in ('powershell -NoProfile -Command "Get-Date -f yyyyMMdd-HHmmss"') do set "TS=%%t"
cd /d "%SF%\play_cwd"
"%SF%\sfauto\exe_copies\1786_movie_v5\MyGameRecomp.exe" "%ELF%" 1>"%SF%\play_logs\movie1786_%TS%_stdout.log" 2>"%SF%\play_logs\movie1786_%TS%_stderr.log"
endlocal
