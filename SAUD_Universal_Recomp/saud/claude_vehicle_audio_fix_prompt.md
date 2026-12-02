# Claude Next-Session Prompt: Fix Missing In-Vehicle / Secondary Audio Channel (SW3Z / SAUD Audio Tool)

## Context & Continuity
1. **User report:** General game audio is working after the silent-movie-audio work, but **in-vehicle / interior audio** (when inside a vehicle/car/mount or secondary audio state) is still missing or cut out.
2. **Continue existing audio work (do NOT restart from scratch):** Build directly on the existing `SAUD Audio Tool` and `cellAudio` / `cellAudioOut` / MultiStream / SAIL changes inside `C:\Users\souds\Documents\Codex\ps3recomp-v020-test\SAUD_Universal_Recomp`.

## Diagnosis Steps
3. Diagnose why the in-vehicle / interior audio channel is silent:
   - Inspect all active `cellAudio` ports, MultiStream sub-mixes/buses, 3D/interior emitters, DSP/reverb/low-pass filter buses, and channel routing (`nChannel`, downmix matrix, secondary ports) during normal play vs while inside a vehicle/secondary audio state.
   - Check whether the vehicle/interior audio uses a separate audio bus, port, or emitter that is not routed through the new `SAUD Audio Tool` / host WASAPI mixer, or gets zeroed/muted by a filter or channel-count mismatch.
   - Compare active ports, peak levels, and bus states against a working reference (RPCS3 or Strikeforce's working audio path).

## Fix & Verification Requirements
4. **Restore the missing in-vehicle / interior audio channel** cleanly so it plays through the host mix in sync without breaking gameplay audio, cutscene/movie audio, or adding latency.
5. **Run a fresh verification test** after the fix:
   - Enter a vehicle / trigger the affected in-game audio state in the sandbox.
   - Confirm audio plays clearly from inside (measured `AUDIO_PEAK=1` / `AUDIO_RATE=1` non-zero output peak on the affected channel/bus).
   - Verify general gameplay audio, cutscene/movie audio, latency (ms), and underrun/hole counts are unaffected or improved.

## Hard Safety & Scope Rules
- **Zero deletions.** Never delete any files, backups, saves, or previous build outputs.
- **Do NOT touch `saud/fast_bot.py`** or unrelated files outside the audio scope.
- **Do NOT modify** `SAUD_Strikeforce_Game`, `sfauto\exe_copies\rc17\MyGameRecomp.exe`, `LINKFILE`, Arabic files, personal saves, `WO3U.exe`, or `stable_backups\LOCKED_hidden_menu_v1.4.3_2026-12-01`.
- Keep all player-facing / tool UI text in **English**. No fake `CELL_OK` or fake PASS. Keep `PS3_HLE_UNRESOLVED=fail`.

## Required Final Report
Report back concisely with:
1. Exact root cause of the missing in-vehicle / interior audio channel.
2. Exact files changed/added with a brief description of each change.
3. Concrete verification test results (measured peaks before/after, latency ms, and confirmation that other audio channels remain working).
