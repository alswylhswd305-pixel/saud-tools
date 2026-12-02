@echo off
setlocal
rem [TEST-1806] 1806: TEST COPY ONLY. 1806 = 1805 + last RSX methods. 1804 SYS + honest RSX handlers. 1804 = 1803 scissor set + 1801 lwc + 1801 gamma + 1800 shadow + 1801_audio downmix + 1801/1802 pacing + 1804 movie/sail/system fixes.
rem Off-switches (=1 restores the older behaviour): 1803: SCISSOR_OFF ATTRMASK_OFF TEXCC_OFF VPXFORM_OFF CLIPRANGE_OFF WINOFS_OFF WINORIGIN_OFF VTXINV_OFF.
rem 1801_audio: SF_DOWNMIX_OLD=1. Pacing: PACE_CLOCK_OFF=1 FPS_TITLE_OLD=1 PACE_LOG_OFF=1 FLUSH_WAIT_OLD=1. lwc: SF_LWCOND=0/2. Gamma/1800: TEX_GAMMA_OFF POLY_OFFSET_OFF SRGB_PACK_OFF VP_BRANCH_BITS_OFF.
rem 1804: MOVIETEX_OFF SAILFIN_OFF AVSYNC_OFF CHMAP_OFF SAIL_SND_GATE_OFF (SAIL_SND_LEAD=blocks) SYS1804_COPYCTL_OFF SYS1804_NPCTX_OFF SYS1804_NPINV_OFF.
rem 1805: RSX1805_CTXDMA_OFF RSX1805_SHADE_OFF RSX1805_MRTBLEND_OFF RSX1805_FILL_OFF (=1 restores 1804).
rem 1805 audio: SF_MIXPACE_OFF=1 (old device-paced burst mixing) SF_TIMERRES_OFF=1. Diagnostics (off by default): SF_MIXWATCH=1 SF_THREADWATCH=name1;name2 SF_LWCTRACE=1.
rem 1806: RSX1806_ZCULL_EN_OFF RSX1806_ZCULL_CONTROL1_OFF RSX1806_POINT_SIZE_OFF RSX1806_POINT_PARAMS_OFF RSX1806_POINT_SPRITE_OFF (=1 restores 1805). SET_TRANSFORM_TIMEOUT 0x1EF8 not handled (undocumented fields).
title [RC5] mip chains + input stage 1 + honest menu (raw mouse, Guide=Options) + F12 capture + native 720p-8K render resolution + settings at start-up + RC1 + in-game Options menu (Esc / View+Menu) (candidate, not golden)
set "SF=%~dp0"
if "%SF:~-1%"=="\" set "SF=%SF:~0,-1%"
rem [1806voice] = 1806 + the voice fix (2026-11-28). Character voices were silent because cellAtracGetStreamDataInfo returned 0x80610341 for every all-on-memory voice clip, so the game dropped the decoder without decoding. SF_ATRAC_ONMEM_OK=1 (default here) returns OK instead; set SF_ATRAC_ONMEM_OK=0 before launching to get the old behaviour. Verified by a hand-played test: 11 voice clips decoded, no all-zero blocks, voices audible.
rem [golden_g3] SF_ATRAC_ONMEM_OK is NOT set here: the exe default (ON) is what is under test.
set "PS3_VFS_ROOT=%SF%\vfs\dev_bdvd"
if not defined PS3_HDD0_ROOT set "PS3_HDD0_ROOT=%SF%\sfauto\state_ringwatch\hdd0"
if not defined PS3_HDD1_ROOT set "PS3_HDD1_ROOT=%SF%\sfauto\state_ringwatch\hdd1"
rem [save-protect] the save root can be overridden (automated tests use a sandbox copy, never the player save)
set "SAUD_PERSONAL_SAVE=0"
if not defined PS3_GAMEDATA_ROOT set "SAUD_PERSONAL_SAVE=1"
if not defined PS3_GAMEDATA_ROOT set "PS3_GAMEDATA_ROOT=%SF%\sfauto\state_ringwatch\gamedata"
set "PS3_DEV_FLASH=C:\Users\souds\Downloads\rpcs3-v0.0.40-19155-ec989781_win64_msvc\dev_flash"
set "PS3_TITLE=[RC2] SAUD Strikeforce release candidate 2 (not golden)"
set "PS3_HLE_TOP=0"
set "SPU_INTERP_UNLIFTED=1"
set "SPU_INTERP_MISS=1"
rem [RC1] native text entry: OSK_AUTO_TEXT is not set (set it before launching to auto-answer)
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
rem [golden_g3] shader cache + warm-up from 1813 (SF_SHADERCACHE_OFF=1 / SF_SHADERWARM_OFF=1 disable). Own cache folder, starts EMPTY (cold) on the first run.
if not defined SF_SHADERCACHE_DIR set "SF_SHADERCACHE_DIR=%SF%\sfauto\shadercache_shared"
set "FRAMELOG=1"
rem [sf-ftoff 2026-11-29] the per-second thread-CPU sampler of the frame log (CreateToolhelp32Snapshot on the render path)
rem caused a 50 ms render stall once per second (village p99 62 -> 23 ms with it off, battle_bench n3_fix vs n3_ftoff). Set FRAMELOG_THREADS=1 to sample again.
if not defined FRAMELOG_THREADS set "FRAMELOG_THREADS=0"
rem [golden_g7] persistent pipeline library ON (SF_PSOCACHE_OFF=1 = G6); SHARED cache folder shadercache_shared (all builds; content-checked, so safe to share) - per-build empty folders made every new build freeze again in battle areas. Shadow rule; SF_ATTR1_SCOPED=0 = golden_g3 behaviour
if not defined SF_ATTR1_SCOPED set "SF_ATTR1_SCOPED=1"
set "PERF=1"
set "FRAMELOG_SLOW_MS=50"
rem [N16 2026-11-29] shadow-pass debug log OFF by default: it hashed 8 KB constant blocks byte by byte from write-combined upload memory every batch (~3.7 ms per crowd frame) and appended to a 590 MB sf_shadow1801.log. Set SF_SHLOG=1 before launching to log again.
if not defined SF_SHLOG set "SF_SHLOG=0"
rem [golden_g3] SF_LWCOND is NOT set here: the exe default (2) is what is under test.
set "SF_ATRAC_LOG=1"
set "SF_VOICE_ZLOG=1"
set "ELF=C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf"
if not exist "%SF%\play_cwd" mkdir "%SF%\play_cwd"
if not exist "%SF%\play_logs" mkdir "%SF%\play_logs"
for /f %%t in ('powershell -NoProfile -Command "Get-Date -f yyyyMMdd-HHmmss"') do set "TS=%%t"
rem [save-protect] copy the save before every launch (nothing is ever deleted; ~0.4 MB each)
rem [save-protect 2026-11-30] only the PERSONAL save is backed up; sandbox saves of automated tests never enter save_backups
if "%SAUD_PERSONAL_SAVE%"=="1" if exist "%PS3_GAMEDATA_ROOT%\dev_hdd0\home\00000001\savedata" xcopy "%PS3_GAMEDATA_ROOT%\dev_hdd0\home\00000001\savedata" "%SF%\sfauto\save_backups\auto_%TS%\savedata\" /E /I /Q /Y >nul
set "FRAMELOG_FILE=%SF%\play_logs\rc5_%TS%_frames.csv"
rem [native N2] SF_N1_OVL_OFF=1 = G9 behaviour (modules interpreted). Interpreter statistics every 10 s; capture of any code still unconverted.
if not defined SPU_INTERP_STATS set "SPU_INTERP_STATS=10"
if not defined SPU_DUMP_UNLIFTED set "SPU_DUMP_UNLIFTED=%SF%\sfauto\native_capture\rc5_%TS%"
if not exist "%SPU_DUMP_UNLIFTED%" mkdir "%SPU_DUMP_UNLIFTED%"
cd /d "%SF%\play_cwd"
"%SF%\sfauto\exe_copies\rc5\MyGameRecomp.exe" "%ELF%" 1>"%SF%\play_logs\rc5_%TS%_stdout.log" 2>"%SF%\play_logs\rc5_%TS%_stderr.log"
echo Game exited with code %ERRORLEVEL%.
endlocal
