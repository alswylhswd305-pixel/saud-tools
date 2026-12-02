@echo off
setlocal
rem [1811combined] TEST COPY ONLY. = 1806voice (all verified fixes: 1800/1801 graphics, 1801 audio downmix, 1801/1802 pacing, 1803 scissor set, 1804 movie/sail incl. layout-8 channel order, 1805 MIXPACE crackle fix + timer res, 1806 RSX, voice fix) + LOG-ONLY frame log. Shadows unchanged from 1806 (no attr1 change). Logs: play_logs\c1811_*
rem [TEST-1806] 1806: TEST COPY ONLY. 1806 = 1805 + last RSX methods. 1804 SYS + honest RSX handlers. 1804 = 1803 scissor set + 1801 lwc + 1801 gamma + 1800 shadow + 1801_audio downmix + 1801/1802 pacing + 1804 movie/sail/system fixes.
rem Off-switches (=1 restores the older behaviour): 1803: SCISSOR_OFF ATTRMASK_OFF TEXCC_OFF VPXFORM_OFF CLIPRANGE_OFF WINOFS_OFF WINORIGIN_OFF VTXINV_OFF.
rem 1801_audio: SF_DOWNMIX_OLD=1. Pacing: PACE_CLOCK_OFF=1 FPS_TITLE_OLD=1 PACE_LOG_OFF=1 FLUSH_WAIT_OLD=1. lwc: SF_LWCOND=0/2. Gamma/1800: TEX_GAMMA_OFF POLY_OFFSET_OFF SRGB_PACK_OFF VP_BRANCH_BITS_OFF.
rem 1804: MOVIETEX_OFF SAILFIN_OFF AVSYNC_OFF CHMAP_OFF SAIL_SND_GATE_OFF (SAIL_SND_LEAD=blocks) SYS1804_COPYCTL_OFF SYS1804_NPCTX_OFF SYS1804_NPINV_OFF.
rem 1805: RSX1805_CTXDMA_OFF RSX1805_SHADE_OFF RSX1805_MRTBLEND_OFF RSX1805_FILL_OFF (=1 restores 1804).
rem 1805 audio: SF_MIXPACE_OFF=1 (old device-paced burst mixing) SF_TIMERRES_OFF=1. Diagnostics (off by default): SF_MIXWATCH=1 SF_THREADWATCH=name1;name2 SF_LWCTRACE=1.
rem 1806: RSX1806_ZCULL_EN_OFF RSX1806_ZCULL_CONTROL1_OFF RSX1806_POINT_SIZE_OFF RSX1806_POINT_PARAMS_OFF RSX1806_POINT_SPRITE_OFF (=1 restores 1805). SET_TRANSFORM_TIMEOUT 0x1EF8 not handled (undocumented fields).
title [TEST-1811combined] Strikeforce 1811combined
set "SF=%~dp0"
if "%SF:~-1%"=="\" set "SF=%SF:~0,-1%"
rem [1806voice] = 1806 + the voice fix (2026-11-28). Character voices were silent because cellAtracGetStreamDataInfo returned 0x80610341 for every all-on-memory voice clip, so the game dropped the decoder without decoding. SF_ATRAC_ONMEM_OK=1 (default here) returns OK instead; set SF_ATRAC_ONMEM_OK=0 before launching to get the old behaviour. Verified by a hand-played test: 11 voice clips decoded, no all-zero blocks, voices audible.
if not defined SF_ATRAC_ONMEM_OK set "SF_ATRAC_ONMEM_OK=1"
set "PS3_VFS_ROOT=%SF%\vfs\dev_bdvd"
set "PS3_HDD0_ROOT=%SF%\sfauto\state_ringwatch\hdd0"
set "PS3_HDD1_ROOT=%SF%\sfauto\state_ringwatch\hdd1"
set "PS3_GAMEDATA_ROOT=%SF%\sfauto\state_ringwatch\gamedata"
set "PS3_DEV_FLASH=C:\Users\souds\Downloads\rpcs3-v0.0.40-19155-ec989781_win64_msvc\dev_flash"
set "PS3_TITLE=[TEST-1811combined] ps3recomp 1811combined"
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
if not defined SF_ATRAC_LOG set "SF_ATRAC_LOG=1"
if not defined SF_VOICE_ZLOG set "SF_VOICE_ZLOG=1"
rem [1811combined] LOG-ONLY real frame log (one CSV row per real Present). Set FRAMELOG=0 before launching to turn it off. PERF is NOT set (no extra timing breakdown).
if not defined FRAMELOG set "FRAMELOG=1"
if not defined FRAMELOG_SLOW_MS set "FRAMELOG_SLOW_MS=50"
set "ELF=C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf"
if not exist "%SF%\play_cwd" mkdir "%SF%\play_cwd"
if not exist "%SF%\play_logs" mkdir "%SF%\play_logs"
for /f %%t in ('powershell -NoProfile -Command "Get-Date -f yyyyMMdd-HHmmss"') do set "TS=%%t"
cd /d "%SF%\play_cwd"
set "FRAMELOG_FILE=%SF%\play_logs\c1811_%TS%_frames.csv"
"%SF%\sfauto\exe_copies\1811combined\MyGameRecomp.exe" "%ELF%" 1>"%SF%\play_logs\c1811_%TS%_stdout.log" 2>"%SF%\play_logs\c1811_%TS%_stderr.log"
echo Game exited with code %ERRORLEVEL%.
endlocal
