# Claude Next-Session Prompt: Continue Silent Movie/Cutscene Audio Fix

## Context & Continuity
1. **User report:** Saud reports that in-game cutscenes/movies play with **no audio at all** — sound is completely silent during movie playback.
2. **Continue existing work (do NOT restart from scratch):** Your earlier session was titled **"SAUD Audio Tool: latency + silent movie audio"** and was already working on latency fixes plus cutscene sound. Inspect what was already written/changed in `SAUD_Universal_Recomp` first and continue directly from there.

## Diagnosis Steps
3. Diagnose why movie/cutscene audio is silent:
   - Check the full audio HLE path for video/movie playback (`cellSail`, `strikeforce_movie.inc`, `cellAudio`, `cellAudioOut`, audio ports, and host WASAPI mixing).
   - Check whether the movie audio stream is routed to a different device/port, dropped because of channel/downmix mismatch (e.g., 6ch SAIL float32 PCM vs 2ch `GetState` / `downMixer=NONE`), or muted while `port 0` stays empty (`ring=[........]`).
   - Check whether any latency changes made by the SAUD Audio Tool affected or broke the movie audio channel.
   - Compare against a working reference (RPCS3 or the Strikeforce port's working audio/movie path).

## Fix & Verification Requirements
4. **Fix cutscene audio** so in-game movies play with clear audio **in sync with the video** (no fake `CELL_OK`, no fake `audio_movies=PASS`, keep `PS3_HLE_UNRESOLVED=fail`).
5. **Run a fresh verification test** after the fix:
   - Play a real cutscene/movie in the sandbox.
   - Verify audio is actually audible and synced with video (not silent at output).
   - Report concrete measured numbers:
     - End-to-end audio latency (ms)
     - A/V sync offset (ms)
     - Movie PCM peak vs `cellAudio` output peak
     - Whether any audio frames were dropped or underruns/holes occurred

## Hard Safety & Scope Rules
- **Zero deletions.** Never delete any files, backups, saves, or previous build outputs.
- **Do NOT touch `saud/fast_bot.py`** or any unrelated files outside the audio tool / movie audio scope.
- **Do NOT modify** `SAUD_Strikeforce_Game`, `sfauto\exe_copies\rc17\MyGameRecomp.exe`, `LINKFILE`, Arabic files, personal saves, `WO3U.exe`, or `stable_backups\LOCKED_hidden_menu_v1.4.3_2026-12-01`.
- Keep all player-facing / tool UI text in **English**.

## Required Final Report
Come back with a concise report containing:
1. Exact root cause of the cutscene silence.
2. Exact files changed/added with a brief description of each change.
3. Concrete verification test results with measured numbers (latency ms, sync offset, peaks, dropped frames/underruns).
