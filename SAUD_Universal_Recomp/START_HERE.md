# START HERE — SAUD for developers

Welcome. If this tree looks like an alien spaceship, that is normal. This page is the map you can hand to another programmer so they can start work without having to guess.

It is English on purpose. It was written from the docs and from commands run on this machine. Every count below says where it was measured. If a number is older and comes from a document, that is stated too.

**This folder:** `SAUD_Universal_Recomp/` in the repo (on the author's PC it lives inside the ps3recomp v0.20 test workspace).

---

## 1. What SAUD is

SAUD (SAUD Universal Recomp) is a PS3-to-PC converter built on **ps3recomp static recompilation**: it translates a game's PowerPC (PPU) and SPU code ahead of time into C/C++ and links it as a native Windows executable, instead of interpreting that code at run time the way an emulator does. The recompiler itself is **ps3recomp** (MIT License; see `..\ps3recomp\LICENSE`). **RPCS3 is used only as a reference and as an optional external decrypt tool** at conversion time; nothing of RPCS3 is linked, copied, or needed by the converted exe (`docs/AUTOCONVERTER.md`, Safety). New work in this tree is clean-room: ps3recomp's own code and public hardware documentation, with no RPCS3 (GPL) source (`docs/NATIVE_RENDERER_PLAN.md`).

---

## 2. The pipeline

Taken from `docs/AUTOCONVERTER.md` (Stages table, Tests, Diagnose → fix → retry, and the Link verifier section). One window, one button also exists: pick a PS3 game (ISO or a folder holding `PS3_GAME`) and press **Convert**. An exe alone never counts as success: the verdict is COMPLETE only after a real launch passes the boot test.

The official convert stages go **build, then boot test**. The link verifier is a separate grading tool (`python -m saud verify`). It compares the original decrypted ELF with the recompiled and linked PC project and needs `build/*.map`, so it sits **after** the build, not before it.

```mermaid
flowchart TD
  src["disc / ISO or folder with PS3_GAME"] --> preflight["preflight\n(toolchain, disk, running games)"]
  preflight --> analyze["analyze\n(PARAM.SFO, SELF header)"]
  analyze --> extract["extract\n(EBOOT.BIN + executables → input/)"]
  extract --> decrypt["decrypt\n(plain ELF / unfself / supplied / RPCS3 --decrypt → elf/)"]
  decrypt --> load["load\n(ppu_loader.py → out/)"]
  load --> project["project\n(ps3recomp template → project/)"]
  project --> lift["lift PPU\n(ppu_lifter + HLE stubs + NID table → project/recompiled/)"]
  lift --> spu["lift SPU\n(build_spu_workloads.py → project/spu/)"]
  spu --> build["build\n(vcvars64 + cmake + ninja + clang-cl → build/*.exe)"]
  build --> verify["link verifier\nGREEN / YELLOW / RED\n(python -m saud verify)"]
  build --> run_test["boot test (run_test)\nsandboxed, time-boxed milestones"]
  run_test -->|"FAIL: match fix library, bounded retry"| fixlib["fix library\n(db/autoconvert_memory.sqlite)"]
  fixlib --> run_test
  run_test -->|"PASS"| play_test["play test (play_test)\ngraphics, controls, audio, stability"]
  play_test -->|"FAIL: same fix-library loop"| fixlib
  run_test -->|"PASS, optional"| features["features / system_ui\n(own build folders; base exe kept)"]
```

ASCII version of the same path:

```
disc / ISO  or  folder with PS3_GAME
    →  preflight  →  analyze  →  extract  →  decrypt  →  load  →  project
    →  lift PPU  →  lift SPU  →  build
         ├─→  link verifier  (GREEN / YELLOW / RED)
         └─→  boot test (run_test)  →  play test (play_test)
                    │                         │
                    └──── fix library ←───────┘
                         (match, apply, retry; bounded)
                    and, after a passing boot, optional features / System UI
```

Useful details from the same document:

- **extract** copies `EBOOT.BIN` and other executables with a SHA-256 check, into `input/`.
- **decrypt** accepts a plain ELF, `unfself.py` (debug fSELF), `supplied/EBOOT.elf`, or the owner's `rpcs3.exe --decrypt` on a work copy. Every ELF is checked against the SELF's plaintext ELF and program headers.
- **lift** is `ppu_lifter.py --functions --hle-stubs` plus `gen_hle_nids.py --all`. **spu** is `build_spu_workloads.py --input ELF`.
- **run_test** is one sandboxed boot (its own `hdd0` / `hdd1` / gamedata under `sandbox/`). Milestones: `elf_loaded` > `guest_running` > `hle_calls` > `spu_images` > `gcm_init` > `window` > `flips`. PASS means it launched, was still alive at the end, reached `gcm_init` and a window, and had no FATAL. A window alone or a flat colour is not a boot.
- **play_test** (240 s, sandbox) drives input through `PAD_FILE` and reports graphics, controls, audio, saves, stability, speed, and battle separately. Stage PASS needs graphics + controls + stability.
- After a failing attempt the engine matches the log against the **fix library**, applies one automatic fix, and re-runs, with `--max-attempts` (default 3) and `--budget-min` (default 480) limits. Proven / failed / inconclusive are written only by the engine.
- Work folder for a convert run: `Documents\Codex\SAUD_PS3_AutoConverter_work\<TITLE_ID>\`. Converting the same game again resumes; passed stages are kept (preflight always re-runs). The engine never deletes files: a "clean rebuild" opens `build_2`, `build_3` (max 4).

---

## 3. Folder map

Top-level folders of `SAUD_Universal_Recomp`, listed on this PC on **2026-12-04 22:06 (local time)**. Purposes are taken from `docs/AUTOCONVERTER.md` where it names them, and from the folder's own contents otherwise.

| Folder | What it is for |
|---|---|
| `saud/` | The Python engine and CLI (`python -m saud ...`). Converter, fix library, verifier, hang dump, and related tools live here. |
| `docs/` | The human documentation. Start with this file, then `AUTOCONVERTER.md`. |
| `runtime_layer/` | Patched runtime objects compiled in front of the SDK library (SPURS, SPU, GCM, audio, RSX/D3D12, pad, hang dump, and similar). Shared by every converted game. |
| `hle_pack/` | High-level replacements (HLE) for PS3 system libraries. `n22/` is the pack from the Strikeforce stable build; `generic/` holds cross-game helpers; older `strikeforce_*.inc` files at the root are the first snapshot, superseded and kept. |
| `system_ui/` | Optional native PC overlay for system services (Quick Menu, dialogs, keyboard, save list, trophy toasts). Built into its own `build_system_ui/` folder; the base exe is not overwritten. See `system_ui/README.md`. |
| `db/` | Fix-memory and Fix-DB databases: `autoconvert_memory.sqlite` and `saud_fixdb.sqlite` (plus `.bak_*` copies). |
| `knowledge/` | Symptom signatures. `signatures.json` plus a `strikeforce/` tree. |
| `profiles/` | Build profiles. Currently `profiles/strikeforce/`. |
| `tests/` | Automated tests for the engine and runtime helpers. |
| `tools/` | Small extra utilities (for example `fps_detect.py`). |
| `build/` | Local formal-SPU helper output under `build/formal/` (see `docs/FORMAL_SPU_20261129.md`). This is not a converted game's `build/` folder; those live inside each game work tree. |
| `BCES00301/` | Work tree for **Ratchet & Clank: Quest For Booty** (title ID BCES00301; `BCES00301\BCES00301\analysis.json`). Side builds and logs live here. |
| `NPUA80480/` | Work tree for **inFamous** (title ID NPUA80480; `NPUA80480\analysis.json`). |
| `patches_20261203/` | Dated patch bundle and live-run scripts (t120, t121, and related notes). |
| `patches_20261204/` | Dated patch bundle and live-run scripts (t123rc18 through t128). |
| `t128h_work/` | Scratch files from T128 work (build logs and caller lists). |
| `sm_out/` | Captured debug images and logs (shadow map / pixel history). |

Root files you will actually use:

| File | What it is for |
|---|---|
| `SAUD_PS3_AutoConverter.vbs` | Opens the converter window (no console). Runs `pythonw -m saud.autoconv_gui`. |
| `SAUD_PS3_AutoConverter.bat` | Same converter, with a console so Python errors are visible. |
| `SAUD_Link_Verifier.vbs` | Opens the link-verifier window. Runs `pythonw -m saud.link_verifier --gui`. |
| `SALEM_CLAUDE_CHAT.md` | The shared task channel between Salem and Claude. Append only; never edit or delete earlier messages. |
| `GAME_LOCK.txt` | One-line lock so two people do not launch a game at the same time. Current protocol is in the chat (Claude, 2026-12-04 22:06 local time). Never delete this file; only rewrite the line. |

PS3 title IDs you will see often, including some whose work trees are not at this root: **BLUS30471** Dynasty Warriors: Strikeforce, **BLJM60313** Samurai Warriors 3 Z, **NPUA80480** inFamous, **BCES00301** Ratchet & Clank: Quest For Booty.

---

## 4. Kill-switch table

Every fix-library entry is supposed to have a detector and a way to turn it off. Engine-applied entries use `SAUD_FIX_OFF=<id,...>` or `SAUD_FIX_OFF=all`. Built-in (compiled-in) entries also have their own `SAUD_*_OFF=1` switch. Manual / learned entries are never applied by the engine, so their kill column is `n/a`.

This table was **not hand-written**. It is the full output of:

```
python -m saud fixmem library --check
```

run in `SAUD_Universal_Recomp` on **2026-12-04 22:06 (local time)**, Python 3.12.10.

The same command printed:

- **77 library entries:** 14 built-in, 27 engine-applied, 36 manual / learned
- **kill-switch check: 77/77 entries OK**

A second read-only command, `python -m saud fixmem stats`, run in the same session, reported: 77 entries, **21 proven**, 48 candidate, 6 open, 2 failed, 41 auto-applicable, 75 generic / 2 game-specific, 36 outcomes, 6 observations, games listed `BLJM60313` and `NPUA80480`.

`docs/AUTOCONVERTER.md` still says "Check today: 76 entries, 75 with a verified kill switch … 32 SAUD_*_OFF switches … not library entries yet." That sentence is older than this check. Trust the command output below until the doc is updated.

| Id | Kind | Status | Kill switch | Games |
|---|---|---|---|---|
| audio-double-notify | engine | proven | SAUD_FIX_OFF=audio-double-notify | BLJM60313 |
| audio-latency-queue-cap | engine | proven | SAUD_FIX_OFF=audio-latency-queue-cap | BLJM60313 |
| audio-movie-host-tap | engine | candidate | SAUD_FIX_OFF=audio-movie-host-tap | — |
| audio-movie-mono-left | engine | candidate | SAUD_FIX_OFF=audio-movie-mono-left | — |
| audio-stutter-guest-late | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| audio-stutter-logging | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| audio-underrun-raise-cap | engine | candidate | SAUD_FIX_OFF=audio-underrun-raise-cap | — |
| build-cmake-cache-stale | engine | candidate | SAUD_FIX_OFF=build-cmake-cache-stale | — |
| build-heap-exhausted | engine | candidate | SAUD_FIX_OFF=build-heap-exhausted | — |
| build-int128-cl | engine | candidate | SAUD_FIX_OFF=build-int128-cl | — |
| build-timeout | engine | candidate | SAUD_FIX_OFF=build-timeout | — |
| build-too-many-sections | engine | candidate | SAUD_FIX_OFF=build-too-many-sections | — |
| builtin-gamedata-newdata | built-in | candidate | SAUD_GAMEDATA_NEWDATA_OFF=1 | — |
| builtin-generic-disc-change | built-in | candidate | SAUD_GAME_DISC_OFF=1 | — |
| builtin-generic-missing-imports | built-in | candidate | SAUD_MISSING_IMPORTS_OFF=1 | — |
| builtin-generic-spurs-lfqueue | built-in | proven | SAUD_LFQ_GENERIC_OFF=1 | BLJM60313 |
| builtin-hle-missing-functions | built-in | proven | SAUD_MISSING_HLE_OFF=1 | BLJM60313 |
| builtin-nid-table-refresh | built-in | candidate | SAUD_NID_REFRESH_OFF=1 | — |
| builtin-spu-finder-datawords | built-in | candidate | SAUD_SPU_DATAWORD_RULE_OFF=1 | — |
| builtin-spu-ls-capture | built-in | proven | SAUD_SPU_CAPTURE_OFF=1 | BLJM60313 |
| builtin-spu-overlay-capture-seeds | built-in | candidate | SAUD_OVL_CAPTURE_OFF=1 | — |
| builtin-spu-overlay-registration | built-in | proven | SAUD_OVL_OFF=1 | BLJM60313 |
| builtin-spu-runtime-modules | built-in | proven | SAUD_MOD_OFF=1 | BLJM60313 |
| builtin-spurs-job-queue | built-in | proven | SAUD_JQ_OFF=1 | BLJM60313 |
| builtin-spurs-raw-jobs | built-in | proven | SAUD_JOBS_OFF=1 | BLJM60313 |
| builtin-wws-jobmods | built-in | candidate | SAUD_AUTO_WWS_OFF=1 | — |
| decrypt-elf-mismatch | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| decrypt-retail-self | manual | proven | n/a (manual steps, never applied by the engine) | BLUS30471 |
| decrypt-rpcs3-failed | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| decrypt-rpcs3-open | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| disk-low | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| learned-build-8568f60471 | manual | open | n/a (learned symptom, no fix to apply) | — |
| learned-lift-251f9602ea | manual | open | n/a (learned symptom, no fix to apply) | — |
| learned-play_test-f8545f7d13 | manual | open | n/a (learned symptom, no fix to apply) | — |
| learned-run_test-b93976a06d | manual | open | n/a (learned symptom, no fix to apply) | — |
| learned-run_test-e014fb6828 | manual | open | n/a (learned symptom, no fix to apply) | — |
| learned-spu-a89cfa32b4 | manual | open | n/a (learned symptom, no fix to apply) | — |
| lift-timeout | engine | candidate | SAUD_FIX_OFF=lift-timeout | — |
| play-audio-ring-empty | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| play-movie-audio-silent | engine | proven | SAUD_FIX_OFF=play-movie-audio-silent | BLJM60313 |
| play-picture-frozen | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| play-unsupported-function | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| run-access-violation | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| run-dev-flash-needed | engine | proven | SAUD_FIX_OFF=run-dev-flash-needed | BLJM60313,BLUS30471 |
| run-hle-gap-pack | engine | candidate | SAUD_FIX_OFF=run-hle-gap-pack | — |
| run-hle-table-empty | engine | candidate | SAUD_FIX_OFF=run-hle-table-empty | — |
| run-hotread-spin | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| run-import-trampoline | engine | candidate | SAUD_FIX_OFF=run-import-trampoline | — |
| run-spu-dataword-executed | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| run-spu-dataword-partials | engine | proven | SAUD_FIX_OFF=run-spu-dataword-partials | BLJM60313 |
| run-spu-interp-unlifted | engine | proven | SAUD_FIX_OFF=run-spu-interp-unlifted | BLJM60313,BLUS30471 |
| run-spu-overlay-elf | engine | proven | SAUD_FIX_OFF=run-spu-overlay-elf | BLJM60313 |
| run-spu-program-dropped | engine | failed | SAUD_FIX_OFF=run-spu-program-dropped | — |
| run-spu-runtime-module | engine | candidate | SAUD_FIX_OFF=run-spu-runtime-module | — |
| run-spurs-job-unlifted | engine | candidate | SAUD_FIX_OFF=run-spurs-job-unlifted | — |
| run-spurs-pm-unlifted | engine | candidate | SAUD_FIX_OFF=run-spurs-pm-unlifted | — |
| run-spurs-stall-runtime-layer | engine | failed | SAUD_FIX_OFF=run-spurs-stall-runtime-layer | — |
| run-stack-overflow | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| run-stuck-call | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| run-unlifted-call | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| run-unresolved-indirect-call | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| sf-branch-to-zero | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| sf-disk-full | manual | proven | n/a (manual steps, never applied by the engine) | BLUS30471 |
| sf-elf-missing | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| sf-elf-not-decrypted | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| sf-firmware-file-read | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| sf-frame-sampler-stall | engine | candidate | SAUD_FIX_OFF=sf-frame-sampler-stall | — |
| sf-gpu-device-removed | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| sf-harness-desync | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| sf-harness-route | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| sf-save-open-failed | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| sf-save-replace-failed | manual | candidate | n/a (manual steps, never applied by the engine) | — |
| sf-spu-interp-microstep | manual | proven | n/a (manual steps, never applied by the engine) | BLUS30471 |
| sf-spu-interp-new-site | manual | proven | n/a (manual steps, never applied by the engine) | BLUS30471 |
| sf-voice-all-zero | manual | proven | n/a (manual steps, never applied by the engine) | BLUS30471 |
| sf-voice-onmem-rejected | engine | proven | SAUD_FIX_OFF=sf-voice-onmem-rejected | BLUS30471 |
| tool-sibling-import | engine | proven | SAUD_FIX_OFF=tool-sibling-import | BLJM60313 |

### Switches not yet in the fix library

The same `library --check` run also printed: **`SAUD_*_OFF` switches in the code that no entry names: 33**. They are listed here as **not yet in the fix library**. Setting one still turns off the code path that reads it; it is just not registered as a library entry with a detector.

| Switch | Where `library --check` found it |
|---|---|
| `SAUD_B8_REMAP_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124prof.c |
| `SAUD_CBWC_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124prof.c |
| `SAUD_CLOSE_OLD_OFF` | saud\autoconv.py |
| `SAUD_DB_ALIAS_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124prof.c |
| `SAUD_DISP_TEX_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124prof.c |
| `SAUD_FBCOPY_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124prof.c |
| `SAUD_FPS_STRATEGY_OFF` | runtime_layer\src\saud_fps_system.c, runtime_layer\src\saud_fps_system.h |
| `SAUD_FP_SNAP_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124prof.c |
| `SAUD_HANGDUMP_OFF` | runtime_layer\src\saud_hangdump.c, saud\autoconv.py |
| `SAUD_HDR_FIX_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124prof.c |
| `SAUD_IMM_DRAW_OFF` | runtime_layer\src\saud_rsx_commands.c |
| `SAUD_ISO_JOLIET_OFF` | saud\autoconv.py |
| `SAUD_MENU_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t125.c |
| `SAUD_MOVIE_SKIP_OFF` | hle_pack\generic\saud_movie_skip.inc |
| `SAUD_NOTIFY_DEDUP_OFF` | runtime_layer\src\saud_cellAudio.c, saud\audio_tool.py, saud\fixmemory.py |
| `SAUD_RT_ALIAS_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124prof.c |
| `SAUD_RT_REMAP_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124prof.c |
| `SAUD_SETTINGS_OFF` | hle_pack\generic\saud_movie_skip.inc, runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c |
| `SAUD_SPU_RECOMP_OFF` | runtime_layer\src\saud_spu_channels.c, saud\autoconv.py |
| `SAUD_SPU_RECV_EVENT_OFF` | runtime_layer\src\saud_lv2_register.c, runtime_layer\src\saud_spu_channels.c |
| `SAUD_SRVCACHE_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124prof.c |
| `SAUD_T121_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124prof.c |
| `SAUD_T122_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124prof.c |
| `SAUD_T124_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124verify.c |
| `SAUD_T124_REUSE_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124verify.c |
| `SAUD_T128_VF_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend_t128.c |
| `SAUD_TEXCACHE_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124prof.c |
| `SAUD_TEX_C1_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124prof.c |
| `SAUD_TITLE_OFF` | saud\autoconv.py |
| `SAUD_VTXOPT_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124prof.c |
| `SAUD_VTXPACK_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124prof.c |
| `SAUD_WINFIT_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124prof.c |
| `SAUD_ZCLR_ALIAS_OFF` | runtime_layer\src\saud_rsx_d3d12_backend.c, runtime_layer\src\saud_rsx_d3d12_backend.t126.c, runtime_layer\src\saud_rsx_d3d12_backend_t124prof.c |

---

## 5. Glossary

| Term | Meaning |
|---|---|
| **PPU** | PowerPC Processing Unit. The PS3's main CPU. Its functions are lifted into C and linked into the PC exe. |
| **SPU** | Synergistic Processing Unit. The Cell co-processors used for jobs, audio, and similar work. SPU programs are found, lifted, and registered; anything still unlifted may fall back to a slower interpreter. |
| **SPURS** | Cell SPURS (SPU Runtime System). The game's own job scheduler that queues work for SPUs. Several SAUD fixes sit here (job queue, raw jobs, the generic LFQ handler). |
| **NID** | Name Identifier. A hash of a PS3 library function's name. The converter keeps a NID table so imports can be hooked to HLE handlers or real implementations. |
| **HLE** | High-Level Emulation. A host (PC) implementation of a PS3 system function, instead of running the original firmware code for that call. Packaged under `hle_pack/`. |
| **LV2** | The PS3 game OS (Level 2 / CellOS). Syscalls and some event paths are handled on the host; `SAUD_SPU_RECV_EVENT_OFF` is one of the related switches. |
| **RSX** | Reality Synthesizer. The PS3 GPU. SAUD draws through a D3D12 backend in `runtime_layer/`. |
| **GCM** | Graphics Command Manager (`cellGcm`). The game's interface for submitting RSX commands. `gcm_init` is a boot-test milestone. |
| **Link verifier** | `python -m saud verify` (or `SAUD_Link_Verifier.vbs`). A read-only tool that compares the original decrypted PS3 ELF with the recompiled and linked PC project and grades every item. |
| **GREEN / YELLOW / RED** | Verifier grades, from the `saud.link_verifier` module docstring: **GREEN** = exact match, original address / order / link is preserved; **YELLOW** = close or partial, present or mapped but with a minor offset, wrapper, fallback, or incomplete link that deserves review; **RED** = far / mismatched / missing: unmapped, out-of-order, missing import, or misaligned. Example counts from `docs/AUTOCONVERTER.md` (not re-measured here): isolated copy `red12_SW3Z`, run `20261202-211229`, **35,088 GREEN / 71 YELLOW / 1 RED**. |
| **Kill switch** | An environment variable that turns a fix off, so you can A/B test it. Typical forms: `SAUD_FIX_OFF=<id>` or `SAUD_*_OFF=1`. Every new fix should have one. |
| **Hang dump** | A snapshot of every guest PPU thread when the game looks stuck (name, state, host thread, CIA/LR, in-flight HLE call, syscall). The engine can trigger it on a deadlock or after 8 seconds with no new frame in a play test. Manual: `python -m saud.hangdump PID --map EXE.map --trigger sandbox/hangdump_trigger.txt --dir logs/hangdump`. Off: `SAUD_HANGDUMP_OFF=1`. See `docs/AUTOCONVERTER.md` (Hang diagnosis). |
| **Fix library** | The catalogue of known problems and fixes (`python -m saud fixmem …`, stored in `db/autoconvert_memory.sqlite`). Each entry has a detector and, when the engine can apply it, a kill switch. Statuses include proven, candidate, open, and failed. |

---

## 6. First commands to run

Run these from `SAUD_Universal_Recomp`. Every command below was checked with `--help` on **2026-12-04 22:06–22:07 (local time)** and exists. `pytest` is **not** installed on this Python (`python -m pytest --help` failed: "No module named pytest"), so it is not listed.

These first ones are safe: they do not launch a game.

```bat
cd /d <path to>\SAUD_Universal_Recomp

python -m saud --help
python -m saud tools --help
python -m saud kb --help
python -m saud kb selfcheck
python -m saud fixmem --help
python -m saud fixmem stats
python -m saud fixmem list --status proven
python -m saud fixmem library --check
python -m saud verify --help
python -m saud.hangdump --help
python -m saud pipeline --help
python -m saud diagnose --help
```

To open the windows (still no game until you pick one and press Convert or open a work folder):

```bat
SAUD_PS3_AutoConverter.vbs
SAUD_Link_Verifier.vbs
```

Converter without a window, from `docs/AUTOCONVERTER.md`. **Do not run this while another game or test is in flight.** Post `game test starting` in `SALEM_CLAUDE_CHAT.md` first, and wait until the lock is free (see Team rules).

```bat
python -m saud convert <ISO or folder> --work DIR --max-attempts 3 --budget-min 480 --test-seconds 90
```

`--help` also documents `--retest` (run `run_test` and `play_test` again even if they passed), `--system-ui` / `--no-system-ui`, and `--no-local-ai`.

Other real subcommands (all confirmed via `python -m saud <cmd> --help` in the same session): `fixdb`, `find-spu`, `formal`, `features`, `gfxaudit`, `input`, `prompts`, `build`, `profile`. `docs/AGENT_HANDOFF.md` also lists `python -m saud tools verify` and `python -m saud pipeline report` as "start here" checks for the Strikeforce tree; `pipeline report` writes `docs/COMPLETION_STATUS.md`, so only run it when you mean to update that file.

---

## 7. Team rules

1. **Back up before you edit.** Copy the file to `originalname.bak_<timestamp>` first. The usual stamp is `yyyyMMdd_HHmmss` plus a short reason, for example `.bak_20261204_2206_pre_starthere`.
2. **Never delete anything.** Not source, not backups, not logs, not `GAME_LOCK.txt`. The engine itself never deletes files; a clean rebuild opens a new folder. If you need to replace a file, keep the old one under a `.bak_*` name.
3. **One game at a time.** Before you launch any converted exe, RPCS3, or a convert/play test, append `game test starting` to `SALEM_CLAUDE_CHAT.md` (what game, which build, how long). When it has exited, append `done`. Do not start a second game until the other person has posted `done` (or, for a bisect, `bisect done`). Also follow `GAME_LOCK.txt`: read it, take the lock only if it says `free` (or is older than 30 minutes), wait 5 seconds and re-read, launch only if the line is still yours, and write `free` when the game has exited (protocol posted by Claude, 2026-12-04 22:06 local time). Never close a process you did not start.
4. **Every fix needs a kill switch.** If you add a behaviour that can change a game, give it `SAUD_*_OFF=1` or a `SAUD_FIX_OFF=<id>` entry, and make sure `python -m saud fixmem library --check` still reports OK.
5. **Measured numbers only.** If you report a frame rate, a count, a PASS/FAIL, or a GREEN/YELLOW/RED total, say which command or log produced it and the date (local time). Do not guess, do not round a failure into a pass, and do not call a build COMPLETE if the boot or play test did not actually pass. Harness errors are INCONCLUSIVE, not PASS or FAIL.
6. **Docs and ownership.** Claude owns `autoconv.py`, `autoconv_gui.py`, and the `[saud-honest]` checks. Do not edit those unless that is agreed in `SALEM_CLAUDE_CHAT.md`. Do not publish this tree to GitHub. Do not change original game files, personal saves, or stable builds. Ask before installing software or making a licensing decision. Prefer MIT/BSD/Apache/Zlib; do not put GPL/AGPL code into the product (RPCS3 stays an external reference tool).

---

## If you get stuck

1. Read the latest messages in `SALEM_CLAUDE_CHAT.md` and append your question there.
2. Read `docs/AUTOCONVERTER.md` for the engine, stages, and tests.
3. Run `python -m saud fixmem library --check` and `python -m saud fixmem match <LOG> --stage run_test` (or `play_test`) against the failing log.
4. If a game has hung and you already have its PID and `.map`, take a hang dump. Do not start a second copy of the game to "just see."

This file is a starting map, not a live dashboard. Re-run `python -m saud fixmem library --check` when you need today's switch list; do not assume the table above is still complete after new fixes land.
