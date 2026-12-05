# F10 / Quick Menu entry for Load Trace Doctor (NOT applied)

File: `system_ui/src/sysui_ui.cpp` (patch made against the copy dated 2026-12-02 22:08, 58,853 bytes).
Patch: `sysui_ui_load_trace_row.patch`.

What it does:
- Adds `R_LOADTRACE` to `enum RowId`.
- In `settings_rows()`, adds a Settings row **only when** the environment has `SAUD_LOAD_TRACE` set (and not "0"): "Load Trace Doctor | Recording (measure only) | Set by the launcher (SAUD_LOAD_TRACE). Report: tools\load_trace_doctor".
- The row is disabled (`enabled=false`): `change_setting()` returns early, so it is not a switch and is never written to `saud_settings.ini`.
- Off by default: no env variable, no row, no change.
- Settings panel height: 11 rows x 50 px + 104 = 654 px, inside the existing 696 px.

How to use (side build only, after the running tests are done; ONE GAME AT A TIME):
1. Back up `sysui_ui.cpp` (copy to `sysui_ui.cpp.bak_<date>_pre_loadtrace`).
2. Apply in a copy of the tree or a side build folder: `git apply --check` then `git apply`, or apply by hand (2 small hunks).
3. Build the side build only. Do not replace the main exe.
4. Launch the side build with `SAUD_LOAD_TRACE=1 PS3_FSLOG=1` and press F10 -> Settings to see the row.
5. After the run: `py -3 tools\load_trace_doctor\load_trace_doctor.py parse <log> --result <result.json>`.

Not done on purpose: no build was run, because the Ratchet test was using the game lock and building would not be "measure only".
