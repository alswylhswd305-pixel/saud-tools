# SAUD Frame Pacing Doctor 1.0: Claude's check (2026-12-05)

Source: `Downloads\SAUD_Frame_Pacing_Doctor_v1.0.zip` (md5 a55ab056eea56f6484c648cad0704013). It was extracted unchanged
to `..\SAUD_Frame_Pacing_Doctor\`; the zip and the extracted files are untouched. My files are in this `saud\` folder only.

## The tool
- `doctor.py` reads PresentMon-style CSVs (plus an optional engine CSV) and writes `report.json` and `report.html`.
  - Standard library only, read-only, no network. tkinter is used only when no manifest is given.
- Metrics: FPS, p50/p95/p99, 1% low, late % (> 1.5x budget), > 50 ms spikes, jitter (mean |dt[i] - dt[i-1]|).
  - It reports the present stream and the display stream separately.
- `compare()` only gives a verdict when exactly one settings key differs, the targets are equal, both runs have display
  timings, and each run has >= 60 s. Otherwise the verdict is "Inconclusive", by design.

## Tests
- `python -I saud/test_doctor_nodelete.py`: **12/12 OK**.
  - These are the 10 shipped tests, rewritten without TemporaryDirectory/mkdtemp (zero-deletion rule). Output goes to
    `saud/test_out/<ts>/`.
  - Plus 2 edge checks: PresentMon 2.x `NA` display values are excluded; a crop on a CSV with only `CPUStartTime` is
    refused.
- The shipped `test_doctor.py` itself was not run, because it creates and deletes temp folders.

## Limits found
1. **True display timing needs PresentMon.**
   - PresentMon 2.6.0 is already on this PC (`Documents\Codex\tools\PresentMon\presentmon.exe`, MIT licence).
   - ETW capture normally needs admin rights (it has `--restart_as_admin`). That is Saud's decision.
2. **Crop needs a time column.** The doctor crops only on `TimeInMs`/`TimeInSeconds`. PresentMon 2.6 knows both the 1.x names
   and the 2.x name `CPUStartTime`, so record with `--v1_metrics` when you need `start_s`/`end_s`.
3. **Any differing settings key counts as a change.** Keep run names, sources and notes OUT of `settings`, or every
   comparison is "Inconclusive".
4. **Jitter includes the monitor's refresh pattern.** On a fixed 144 Hz screen, 60 fps alternates between 2 and 3
   refreshes (13.9 / 20.8 ms), giving about 6.5 ms display jitter with perfectly even presents. The README itself warns
   about this ("test 120 Hz or VRR").
5. **Engine CSV.** Our FRAMELOG has no `simulation_id` and no SPU wait times. The converter fills only `gpu_frame_ms`
   (gpu_ms) and `present_wait_ms` (present_ms). Everything else stays blank (not zero).

## Converter for our runs: `saud/sw3z_to_doctor.py`
`python -I saud/sw3z_to_doctor.py OUT NAME=RUN_DIR@target@k=v,...@LO-HI`

- **present stream:** our `frametime.csv` (FRAMELOG=1, one row per real Present).
- **display stream:** Salem's `dd_*.csv` desktop-duplication windows, as time between two DISTINCT screen images.
  - This is a proxy, not PresentMon: it covers the whole screen, so other windows count too.
- **LO-HI:** the dd window numbers to keep, chosen from the run's `scene_sheet.jpg`.
- Read-only on the run folders. Output goes to a new folder every time.

## First real result: SW3Z battle gameplay only (`saud/battle_20261205-172828/report/report.html`)
- **Runs:** Salem's T-148 runs, windowed 1296x740, primary screen 3840x2160 @ 144 Hz, frame generation off.
  - Battle windows were picked from the scene sheets: pc dd_10-16 (210 s), pc30 dd_06-11 (180 s).

| | presents/s | present p50 / p99 ms | presents > 50 ms | display interval in 144 Hz refreshes |
|---|---|---|---|---|
| 60 cap | 56.4 | 16.7 / 21.3 | 7 (max 3476 ms) | 2: 6335, 3: 5396 (13.9 / 20.8 ms) |
| 30 cap | 28.96 | 33.3 / 33.8 | 9 (max 2402 ms) | 4: 997, 5: 3910 (27.8 / 34.7 ms) |

Reading (measured, not proven cause):
- **(a) Presents in battle are mostly even** at both caps. The "bimodal 10-14 / 20-25 ms gaps" are the 144 Hz refresh pattern,
  not uneven presents.
- **(b) Each frame stays on screen for an uneven time.** On a fixed 144 Hz screen this is 2 or 3 refreshes at 60 fps, and
  4 or 5 at 30 fps. A 30 cap does not remove it, which matches "still stutters at 30". Untested fix: a 120 Hz screen mode
  (60 and 30 divide evenly) or VRR (G-Sync/FreeSync).
- **(c) There are also real game-side hitches.** In 210 s of battle at 60, there are 7 presents over 50 ms and 367 frames of
  20-25 ms; heavy scenes (1500-2100 draws) drop to 51-53 presents/s.
- **(d) At 30 the screen stalls more often than the presents do.** 32 screen gaps over 50 ms against 9 presents over 50 ms
  (at 60: 9 against 7). The cause is unknown: possibly repeated images, game hit-stop, or other windows.
- **Not covered:** Saud's 4K fullscreen/FG runs (pc4k, pcfg) have no screen capture. Their present stream alone is even
  (p99 17.2 ms over the whole run), which proves nothing about the screen.
