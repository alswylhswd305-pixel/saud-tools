# SAUD Engine Diagnostics 1.0 — standalone analyzer
Windows 11, Python 3.10+ (Python launcher `py`), no third-party Python dependencies. Read-only with respect to the game. No game binaries or saves included. This is a standalone analyzer, NOT a native game plugin.

## Start
1. Extract the ZIP to a writable folder.
2. Double-click `Start_Demo.bat`. Browser opens an English dashboard with synthetic demo data.
3. `Run_Tests.bat` runs the automated tests.
4. For instrumented capture data, use `Start_Live_Watch.bat`. The index polls for new stage reports. Drop matching `<key>.reference.json` and `<key>.current.json` into `inbox/`. Each key must identify the same map/segment/run pair. Use unique keys to retain history. The watcher retries invalid/incomplete files and regenerates changed reports. The BAT retries nonzero exit codes; closing the console stops it. This is not a system service and does not restart the game.
5. Manual analysis: `py -3 radar.py compare reference.json current.json --out reports/my_run`.

F10 toggles report panels when the browser has focus, NOT inside the game. The dashboard is a separate window/tab; it is not an overlay. Reload a stage report to see new data. SVG maps show X/Z bounds, not full polygon meshes. Reports include SVG, JSON and CSV. All demo results are labeled.

## Color rules
Green = verified render and collision; yellow = reference-rendered object currently invisible with confirmed collision; red = missing in complete matching capture or confirmed missing render/collision; blue = reference collision missing but render present; muted green = visual match without verified solid collision; gray = unknown; purple = extra; orange = world bounds differ. Non-solid decorations are not marked missing collision merely because they lack collision. Capture completeness is a producer assertion, not something this analyzer can verify. Intentional invisible barriers must be in the reference data.

## Audio
Voice/music/SFX lanes compare peak simultaneous event counts and estimated summed power. Red flags identify count differences, relative masking (6 dB heuristic) and matched voice priority differences. These are diagnostic hints, not proof of a missing mixer routine. Levels must represent comparable post-gain estimates. This is not waveform source separation. Constant event gain: split events into stable segments with distinct matching IDs when gain changes, or extend the schema in a later version. Incomplete audio suppresses flags. The common duration alone is compared. Priority comparison assumes common mapping; higher numbers are not assumed higher priority.

## Integration status
The analyzers, report UI, command-line, file watcher and capture contract are implemented. Live RSX/D3D12 and collision/audio extraction, in-game F10, full level traversal and real game validation are not implemented. See `adapters/INTEGRATION.md`. Do not replace the stable build. Windows launchers were not executed in this Linux test environment. No GitHub files modified.
