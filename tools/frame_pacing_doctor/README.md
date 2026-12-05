# SAUD Frame Pacing Doctor v1.0
Standalone offline diagnostic tool. Python 3.10+ on Windows; standard library only. No game files are modified. PresentMon is a separate capture tool; it is not bundled. This package does not itself repair or capture the game.

## Start
1. Extract ZIP, install Python if needed (including tkinter and Windows py launcher).
2. Double-click START_DEMO.bat. Synthetic demonstration, not game data.
3. Capture your game with Intel PresentMon: https://github.com/GameTechDev/PresentMon/releases . Export per-frame CSV with display timing and present timing. Select the native game process. Record the same battle replay, after warm-up, for at least 60 seconds. Keep one process/PID/swapchain. Use the same capture method and refresh/VRR/VSync settings. Disable other overlays for the experiment if practical.
4. Copy demo/manifest.json to a new folder with your CSVs; remove `synthetic: true` ONLY for real data. Edit filenames, actual settings, target, and process/PID/swapchain if needed. Optional start_s/end_s crop by elapsed time from first sample of selected process. Engine CSV must already be restricted to the same scene/window. Run START_ANALYSIS.bat and select the manifest; reports are under output/. Alternatively `py -3 doctor.py path/to/manifest.json --out reports --open`.

## Metrics
Present FPS and display FPS are calculated independently as 1000 / mean valid positive interval. P95/P99 frame time in milliseconds; 1% low = 1000 / mean slowest ceil(1% of samples). Late = >1.5 times target budget; 50 ms spikes and mean absolute successive interval difference (jitter). Frame types reflect only what the capture reports. Unknown data stay unknown. `MsBetweenDisplayChange` preferred; `DisplayedTime` fallback. Present-only data cannot prove display cadence. Excluded dropped display rows are not counted as displayed. Capture interval sums are approximate. Graph bins preserve peaks.

## Controlled experiment
Baseline: current 4K, current SPU mode, actual frame-generation setting. Change ONE variable per trial: internal resolution only; FG toggle only; validated native SPU implementation only (never force unsupported jobs). Keep target FPS, display mode, display refresh, VRR, VSync, replay, build and settings unchanged except the tested factor. Use an A/B/A sequence, repeat three times. For 30 vs 60, inspect each absolute trace against its own target; automated comparison intentionally disallows unequal targets. At fixed 144 Hz without VRR, 60/30 may not divide refresh evenly; separately test 120 Hz or VRR if supported. Measure simulation cadence independently. Use same game speed and avoid loading/cutscenes in the battle window. Do not conclude causation from one comparison. Thresholds (15% p99 improvement, less jitter, >=95% baseline FPS, no increase in late %) are conservative heuristics, not certification.

## Output
report.html (offline dashboard, peak plot), report.json (machine-readable metrics and comparisons). No automatic setting changes. Engine telemetry optional and needs integration (see INTEGRATION.md). Do not interpret missing telemetry as zero. Repeated simulation ID may be legitimate interpolation or a held scene. Frame-type detection depends on PresentMon and driver support.

## Tests
`py -3 make_demo.py` regenerates sample CSV files. `py -3 -m unittest -v test_doctor` tests analysis. Windows UI and real game capture are not verified in this release.
