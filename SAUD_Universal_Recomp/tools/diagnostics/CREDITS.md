# Credits and licence of this folder

**SAUD Engine Diagnostics 1.0** (`radar.py`, the report viewer, the demo data, `test_radar.py`, the BAT launchers,
`adapters/INTEGRATION.md`, `adapters/publish_capture.py`) was **generated with ChatGPT for Saud** (the repository owner).
The original, unchanged `radar.py` is kept in `original_v1.0/radar.py`.

**Changes and additions by Claude (AI assistant, 2026-12-05), reviewed by the owner:**
- `radar.py`: render-only captures (collision unknown) now get real colours instead of all gray (`SAUD_RADAR_STRICT_COLLISION=1`
  restores the v1.0 behaviour). See `CHANGES_SAUD.md`.
- `test_render_only.py`: 7 extra tests for that change.
- `adapters/sw3z_radar_adapter.py`: first real adapter (cull snapshot of one game -> radar JSON, with `--exclude-larger-than`).
- `adapters/radar_preview.py`: PNG preview of a report.
- `test_sw3z_adapter_synthetic.py`: tests for the adapter on an invented snapshot (added by the owner's assistant).
- Repo wiring (paths) of the adapter was adjusted for this repository layout; the adapter no longer writes the absolute path of its input file.

**Not included:** real game captures, memory dumps, object boxes or reports made from them, and the generated `demo_report/`
(`Start_Demo.bat` or `python radar.py compare demo/training.reference.json demo/training.current.json --out reports/demo` rebuilds it
from the synthetic demo files in `demo/`).

**Licence:** AGPL-3.0-or-later, or a commercial licence from the repository owner, like everything else here
(see `LICENSE`, `NOTICE.md`, `COMMERCIAL-LICENSE.md` in the repository root). This tool only reads data you give it and
never touches a game.
