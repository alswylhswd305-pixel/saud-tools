# Integration contract for Claude / engine developer
Target: SAUD Universal Recomp and a separately instrumented RPCS3 sandbox. Keep the adapter opt-in and read-only. No hooks or writes to saves. Use a separate build and retain stable executable.

## Capture fields
See demo JSON for a valid example. Required top-level: `scene`, `source` (reference/current), `coordinate_space`, `time_origin`, `level_basis`, `priority_basis` (nonempty strings), `demo` (false for real capture), `geometry_complete`, `audio_complete` (booleans), `duration` (seconds, max 3600), `geometry`, `audio`. Matching strings and ID conventions across builds are essential. Never label screenshots or incomplete camera coverage as complete geometry.

Geometry per object: stable `id`, `x,z,w,d` (minimum X/Z and extent, positive extents), `rendered`, `collision` (true/false/null). Record actual draw/visibility evidence, not merely draw submission. Stable identities should be based on asset/instance/transform identity and mapped across builds; never use transient pointers/draw index alone. Capture static instance inventory, transforms, draw submission, shader/cull/depth outcomes and collision metadata separately. Distinguish intentional invisible barriers and non-solid objects. For world coverage, use a verified object inventory or deterministic multi-camera traversal with a coverage manifest; include the same LOD and scene state. Do not declare absence where coverage is unproven.

Audio event: stable `id`, `type` (voice/music/sfx), `start,end` scene-relative seconds, `db` comparable post-gain estimated dBFS, `priority` number or null. Instrument event start/stop, mixer bus, gain changes and channel allocation; use synchronized scene marker. For missing gains or uncertain IDs, do not fabricate data. Mark incomplete and extend adapter/contract as necessary. Add original event source ID and trace locations in side logs for debugging. Audio duration and geometry snapshots need a matched scene state; dynamic objects should be captured at the same event marker.

Use `publish_capture.py` to atomically publish the snapshots. Unique key per run/stage. The analyzer uses only the JSON schema; no direct connection to the running game is currently present.

## Acceptance before claiming game-ready
- Instrument both engines with matching ID mapping; show two independently captured maps, coverage and coordinate calibration.
- With fix enabled/disabled compare actual missing geometry and intentional barriers, confirm no false red due to camera coverage.
- Inject known missing draw, missing collision and duplicate audio in test builds; confirm expected color and time flags.
- Compare event logs and original audible recordings; confirm missing ducking/priority cause via mixer state before editing.
- Implement engine F10 as a separate read-only diagnostics toggle or IPC command, avoid existing menu conflicts. Sidecar watcher can run while game is active; a real overlay needs engine support.
- Measure frame time, memory, audio, stability and save behavior with diagnostics disabled and enabled. Verify restart and stage transitions on Windows. Keep capture opt-in and bounded; don't block rendering/audio threads.
