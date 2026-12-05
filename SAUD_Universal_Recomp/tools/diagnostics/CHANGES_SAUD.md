# Changes to SAUD Engine Diagnostics 1.0 (Claude, 2026-12-05)

Extracted from the original SAUD_Engine_Diagnostics_v1.0 zip (made with ChatGPT); the original `radar.py` is kept in `original_v1.0/`.

## 1. radar.py: render-only captures get colours ([saud-renderonly])
- With `collision: null` the shipped code returned `unknown` (gray) even for a confirmed render difference. That
  contradicts this tool's own README (red = confirmed missing render; muted green = visual match without verified
  collision), and it turned every capture without collision data all gray.
- Now: reference rendered + current not rendered + collision unknown -> `missing_render` (red); both rendered +
  reference collision unknown -> `render_match` (muted green). Every collision rule is unchanged.
- Kill switch: `SAUD_RADAR_STRICT_COLLISION=1` restores the v1.0 behaviour.
- The original file is kept as `radar.py.orig_v1.0` locally (md5 27f267f8ed932db199a39d0da3bdf735; published as `original_v1.0/radar.py`).
- Tests: `test_render_only.py` (7 tests, no temp folders). 15 shipped tests pass. `test_exports`, `test_watch` and
  `test_escape` were not run, because they create and delete temporary folders (zero-deletion rule).

## 2. First real adapter (SW3Z / BLJM60313)
`adapters/sw3z_radar_adapter.py RAW.bin --source reference|current --scene TEXT --out X.json [--exclude-larger-than 50000]`

- **Input:** one raw snapshot from `cullcam_sampler.py --raw`, a read-only memory read of the game's StageObjVFCull
  job. It works on RPCS3 and on our build.
- **Inventory:** all 800 static stage objects the game culls, as top-down X/Z boxes. The IDs are hashes of the
  boxes, so they are stable across builds.
- **`rendered`:** the game's own in-view decision for each object, not a confirmed pixel. `collision` is null
  because it is not captured yet.
- **`--exclude-larger-than`:** leaves out the stage-wide sky/terrain bound (234,000 units), which shrinks the map to
  dots. Every excluded object is listed in `producer.excluded`.

First result (castle-town flyover, same camera):
- RPCS3 vs our build before the fix: 23 red, all in job slots 0-20 (= the LS-layout bug), 59 green, 717 gray.
- RPCS3 vs our build with `[saud-jobbss]`: 0 red, 82 green, 717 gray.
- (The reports and the raw snapshots they came from are real game captures and are not published.)

## Not done yet
Collision data, audio events, live/attach mode, whole-map traversal (only objects the camera saw get a colour).
