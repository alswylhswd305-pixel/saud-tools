# SAUD Load Trace Doctor v0.1

**Measure only.** Reads the log of a test run that already happened and shows what the game was doing while a stage loaded, up to the crash or stall. It never changes the game, the build, `saud_settings.ini` or any file it reads. Python 3.9+ (standard library). Pillow is used for the PNG when it is installed; without it the PNG is a plain colour strip and the HTML still has everything.

## Run
```
py -3 load_trace_doctor.py parse <game log> --result <result json> --out <folder> --label "<name>"
py -3 load_trace_doctor.py ab examples\manifest_example.json --out <folder>
```
`START_PARSE.bat <log> [result.json]` does the first command with default output next to the log.

Output folder:
- `report.html` - timeline (hover a box for the reason), last 10 s before the crash, last load events, SPU interpreter vs lifted, draws/presents, last HLE calls, what is not measured.
- `timeline.png` - same timeline as an image.
- `events.csv` - every recognised event: estimated time, log line, category, kind, detail.
- `timeline_bins.csv` - one row per second with the colour and the reason.
- `summary.json` - all numbers.

## Colours (one box per second)
- **Green**: load events or frames going forward.
- **Yellow**: slow. Present gaps of 50 ms or more in that 5-second pacing window (including >= 250 ms gaps, whose exact second the log can't place), a new SPU interpreter site, or a missing file.
- **Red**: a fault (NULL read/call, process exit, FATAL) or the renderer's 1-second stat line stopped (render stalled or stopped).
- **Grey**: no data (before the renderer starts).

## What it reads (existing log lines only)
| Measurement | Log lines used | Limits |
|---|---|---|
| 1. File / streaming loads | `[fs] open/read/stat/opendir/mkdir`, `[FSDBG] cellFsFstat`, `[cellSaveData]`, `[SYS] sys_ppu_thread_create/exit` | `[fs]` lines need `PS3_FSLOG=1`. No LOD or streaming-priority events exist in the runtime. |
| 2. SPU interpreter vs lifted | `[spu-smc] NEW site`, `[spu-smc] total hand-offs N`, `interpreting unlifted`, `branched into unlifted`, `PM NOT LIFTED`; lifted: `[saud-spurecomp] ... VERIFIED`, `lifted region`, `[spu-raw] START`, `[spu_workload] dispatch HIT/MISS` | The hand-off total is printed only at powers of two, so the count is a **lower bound**. No time spent per job is logged. |
| 3. Memory and draws | `[sys_memory] allocate / mmapper_allocate_memory`, `[cellGcmSys] MapEaIoAddress`, `[sf-frame] last_draws` (per 300 flips), `[sf-gputime]` batches (per second), `[sf-pace1801]` (per 300 presents), `[D3D12] draw_* #N`, screenshot window titles | **Not per frame.** Game-heap allocations are not visible. |
| 4. Timeline | everything above | Times are estimates (see below). |
| 5. A/B | manifest | One variable per trial, A/B/A order checked. |

## Time model (be careful)
Log lines have no clock. Times are interpolated by line number between anchors: launch = 0 s, the harness's `[ab] press ... at N s` lines, the process end (`elapsed_s` in the result JSON, or the bounds between the last logged press/screenshot and the next one scheduled), and the renderer's ~1-second `[sf-gputime]` lines lined up with those anchors. Game stdout is buffered (up to ~50 ms), and presses are polled every 0.5 s. Treat times as +-1 s.

## A/B manifest (like Frame Pacing Doctor)
See `examples/manifest_example.json`. Each trial has `name`, `log`, optional `result`, and `settings`. Only ONE setting may differ from the baseline, and all B trials must change the same one. `sequence` must be A/B/A (ABA, ABABA...). The tool reports only differences that are the same across all A runs and all B runs. It is never proof of cause on its own. Set `"synthetic": true` for made-up data; it is shown on the report.

Good single variables for the Ratchet load crash: `SPU_INTERP_*` / a lifted-job promotion, `PS3_FSLOG` on/off (logging cost), HLE trace on/off (`HLE_BT_EVERY`, which slows the game about 6x), one patch on/off.

## Needs runtime telemetry (not in logs today)
See `RUNTIME_TELEMETRY.md`: a QPC timestamp on load/SPU/alloc lines, per-frame draw and alloc counters, per-job interpreter time.

## F10 menu
`f10_patch/` has an **unapplied** patch for `system_ui/src/sysui_ui.cpp`: an information-only Settings row "Load Trace Doctor - Recording (measure only)", shown only when the launcher sets `SAUD_LOAD_TRACE=1`. Off by default, never a switch, never saved to `saud_settings.ini`. Build it only in a side build. See `f10_patch/F10_PATCH.md`.

## Tests
`py -3 -m unittest -v test_load_trace_doctor` (uses a small synthetic log; no game needed).
