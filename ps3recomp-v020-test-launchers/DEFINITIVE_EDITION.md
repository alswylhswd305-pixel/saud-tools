# Dynasty Warriors: Strikeforce — SAUD native PC edition (unofficial)

Status: 2026-11-29. Everything below marked **verified** was measured by automated runs on this PC (RTX 5080,
i7-14700F, 3840×2160 monitor) with sandbox saves; nothing here was played by hand. Your own save and the original game
files were never modified. Stable builds (N19 baseline and all earlier ones) are preserved in `sfauto/exe_copies/`.

## How to play
1. Run **`PLAY_Strikeforce_DEFINITIVE.bat`** (settings window) → **PLAY**. Defaults: build `native_n22`, native 4K
   (render scale ×3), borderless fullscreen, VSync on, SDL3 controllers on, save backup before every launch.
2. Without the window: `PLAY_Strikeforce_RELEASE_N19.bat` (verified baseline, 720p rendered, upscaled to the monitor).

## Settings window (all options map to real engine switches)
| option | values | engine switch |
|---|---|---|
| Build | native_n22 (recommended), native_n21, native_n19 | which exe in `sfauto/exe_copies` |
| Render resolution | 1280×720 ×1 … up to the monitor (3840×2160 = ×3) | `SF_RENDER_SCALE` (needs fullscreen) |
| Display | borderless fullscreen / windowed 1280×720 | `SF_HIDPI` |
| Upscale filter | point (sharp) / bilinear | `SF1806_HIDPI_BILINEAR` |
| Frame rate | 60 (original game speed) | — (see limitations) |
| VSync | on / off | `D3D12_VSYNC` |
| Controllers | SDL3 (Xbox, DualSense, DualShock 4, others) / XInput only | `SF_SDL3_OFF` |
| Stick dead zone | 0–16000 | `SF_PAD_DEADZONE` |
| Save backup | on / off | copies `savedata` to `sfauto/save_backups/auto_<time>` |

## What is done and verified
- **Native code.** All PPU code native (6,044 function pointers, 11,772 reachable functions; 0 real undecoded
  instructions). All 41 SPU programs in the EBOOT native plus the run-time modules; **0 interpreter hand-offs** (SPU and
  PPU) on the automated village + crowd-battle route since N19 (`tools/out/STATIC_COVERAGE_20261129.md`).
- **System libraries.** 346 imports: 0 used-but-unimplemented (`tools/out/HLE_IMPORT_AUDIT_20261129.md`).
- **Graphics.** D3D12; **native 4K** rendering (every render target, depth buffer, viewport and scissor at 3840×2160,
  not an upscale) — crowd battle 59.7–59.8 fps, picture verified at full resolution (HUD, minimap, shadows, bloom).
  D3D12 Debug Layer validation: 0 errors / 0 corruption over 12,000 batches.
- **Performance.** 60 fps in the village and in crowded battles (≈2,700 draws/frame) at 720p and at 4K; p95 ≈18–19 ms.
- **Shader stutter.** The first-battle hitch (116–125 ms) is gone: fragment-program constants now come from a per-draw
  buffer, so shaders no longer change when the game patches constants; the persistent cache then hits every time.
  Remaining hitch ≥100 ms: one during the opening logo movie (game side), before gameplay.
- **Audio.** Final mix checked automatically on every candidate: 0 clipped samples, no dropouts during play.
- **Keyboard + mouse** (native_n23, built, automated regression queued): WASD move, mouse camera (SF_MOUSE_SENS), LMB attack, RMB charge, Space jump, E musou, Q guard, F/MMB R1, R/T triggers, Enter start, Tab select; active when no controller is connected; mouse released on Alt+Tab.
- **Controllers.** SDL3 3.4.20 (official, zlib licence, `SDL3.dll` next to the exe): Xbox / DualSense / DualShock 4 by
  button position, hot-plug + reconnect to the same port, rumble, dead zone; verified detection of an Xbox Series X pad.
  Keyboard play and XInput remain as before.
- **Missions.** All 145 quest records decoded from the game's own data (`tools/out/QUESTS_145_20261129.md`): 142 are in
  the progression tables (3 campaigns × 6 chapters, duels, specials, arena). Developer Mode selects any quest directly
  (`sfauto/tools/sf_mission_sweep.py`); automated sweep results: `sfauto/battle_bench/*_sweep_*/sweep.md`.
- **Files.** Only EBOOT.BIN needs conversion; LINKDATA.BIN, movies, voices and music are used in their original format
  (`tools/out/FILE_CLASSIFICATION_20261129.md`).

## Limitations (honest)
1. **120 / 144 fps rendering is not available; high-refresh monitors are supported.** On a 120/144/240 Hz monitor (this PC: 144 Hz) turn VSync off in the launcher = VRR mode: with G-Sync/FreeSync the 60 game frames are shown evenly (no 2-3-2-3 judder). Why not more frames: The game advances its simulation once per presented frame (its frame limiter
   counts 60 Hz vblanks). Presenting faster would speed the game up; a slower cap would slow it down. True high frame
   rates need render/logic decoupling with interpolation inside the game's own update code, which is not implemented.
   Frame generation (FSR 3 / DLSS FG) would need an SDK and your approval, and would be generated frames, not native.
2. **DLSS / FSR / XeSS, anti-aliasing options, 16× anisotropic filtering, texture packs: not implemented yet.** Native 4K
   rendering replaces upscaling for now. Higher-resolution shadows come automatically with the render scale.
3. **Missions are entered and fought generically, not finished.** The sweep verifies that each mission loads, runs at
   60 fps with 0 interpreter use and does not crash in 45 s of fighting; it does not win missions or reach every boss
   phase. Gatekeeper story progression after real victories is untested by automation.
4. **DLC**: 2,413 LINKDATA index entries (quest ids 157–171, 242–301) are not present locally; not testable.
5. **Not yet implemented system calls**: in-game save delete (`cellSaveDataDelete2`), quit-to-system
   (`sys_prx_exitspawn_with_level`) — reachable but never called in any session; close the game with its window.
6. **Logging**: the runtime still writes ~15 MB of trace text per session (no measured fps cost). Test output is rotated automatically (`sfauto/tools/sf_housekeeping.py`: automated logs gzip-compressed, periodic screenshots thinned, tests refuse to start below 20 GB free).
7. **System files**: fonts/firmware are read from the local RPCS3 `dev_flash` folder; online multiplayer is left to
   community development.

## Engineering record
`sfauto/ENGINEERING_JOURNAL.md` (build table, verified facts) and `sfauto/tools/out/STABILIZATION_20261128.md`
(sections 37–45 cover this work). Builds: n19 (baseline), n20 (+SDL3), n21 (+native render scale), n22 (+fp-constant buffer), n23 (+keyboard/mouse),
n24 (+SPU program 9d95 missed entries, candidate), n25 (+anisotropic filtering, candidate) — each is one object swapped into the previous verified link, each with its own folder and build script.
