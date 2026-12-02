# Claude Next-Session Prompt: Fix Windows Audio Output Routing & Volume Mixer Integration (SW3Z / SAUD Universal Recomp)

## Context & Problem
1. **User report:** Saud played the Sengoku Musou 3 Z / Samurai Warriors 3 Z (`BLJM60313`) PC build and reports that **sound quality is bad** and **in-game audio is not entering Windows Audio properly** (it does not appear/mix cleanly as expected in the Windows Volume Mixer).
2. **Goal:** Build or fix the Windows audio output backend/tool inside `C:\Users\souds\Documents\Codex\ps3recomp-v020-test\SAUD_Universal_Recomp` so all game audio routes cleanly through native **Windows WASAPI** (shared mode by default so Windows Volume Mixer works cleanly, with clean format negotiation / resampling / channel mapping, and optional fallback/exclusive flag if needed) and appears as a proper named session in the Windows Volume Mixer with clean, distortion-free sound.

## Diagnosis & Implementation Steps
3. Inspect the current Windows audio output path (`runtime_layer/cellAudio.obj`, `sfauto/fixAudioFollow/src/cellAudio.c`, `SAUD Audio Tool` changes, and WASAPI `IAudioClient` / `ISimpleAudioVolume` / `IAudioSessionControl` setup):
   - Check why the game's audio stream is missing, misrouted, clipping, distorting, or failing to register cleanly in the Windows Volume Mixer (e.g. wrong `AUDCLNT_SHAREMODE`, missing `CoInitializeEx`, device format/sample-rate mismatch vs 48 kHz float32, missing `AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM | AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY`, wrong channel layout/downmix, or buffer/period overrun/underrun).
   - Ensure the WASAPI shared-mode session registers cleanly with a clear display name (e.g. game title / exe name), responds properly to Windows Volume Mixer slider & mute changes, handles default audio device switches (`IMMNotificationClient` / device invalidated recovery), and mixes cleanly with low latency (~16–20 ms) and zero clipping/crackling.
   - Ensure all game audio channels — general gameplay audio, cutscene/movie audio (`cellSail`), and secondary/in-vehicle audio buses — route through this single clean Windows audio output path.

## Concrete Verification Test Steps
4. After implementing and rebuilding, run a real verification test:
   - Launch the game (`SAUD_PS3_BLJM60313.exe`).
   - Check the **Windows Volume Mixer** (`IAudioSessionManager2` / session enum or live verification): confirm the game's audio stream appears as its own separate entry with active audio meter peaks.
   - Adjust volume and mute from Windows Volume Mixer and confirm the game's output responds immediately without crashing or stalling.
   - Verify **general gameplay audio**, **cutscene/movie audio**, and **in-vehicle / secondary audio** all play cleanly through the new Windows audio path with measured `AUDIO_PEAK=1` / `AUDIO_RATE=1` stats (latency ms, clipping/underrun count = 0 or improved).

## Hard Safety & Scope Rules
- **Zero deletions.** Never delete any files, backups, saves, or previous build outputs.
- **Do NOT touch `saud/fast_bot.py`** or unrelated files outside the audio output scope.
- **Do NOT modify** `SAUD_Strikeforce_Game`, `sfauto\exe_copies\rc17\MyGameRecomp.exe`, `LINKFILE`, Arabic files, personal saves, `WO3U.exe`, or `stable_backups\LOCKED_hidden_menu_v1.4.3_2026-12-01`.
- Keep all player-facing / tool UI text in **English**. No fake `CELL_OK` or fake PASS. Keep `PS3_HLE_UNRESOLVED=fail`.

## Required Final Report
Come back with:
1. Exact cause of the bad sound quality / missing Windows Volume Mixer routing.
2. Exact files added or changed with a brief summary.
3. Concrete verification results (Windows Volume Mixer entry confirmed, volume control working, latency ms, underrun/clipping counts, and general + cutscene + in-vehicle audio status).
