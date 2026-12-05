# saud-tools

Public collection of the tools, scripts and documentation written by Saud Alsuwailih.

This repository contains **source code, scripts and documentation only**. It deliberately contains
no game data (no PKG, RAP, EDAT, SPRX, SELF, ELF, EBOOT, ISO or firmware files), no compiled
binaries (no EXE, DLL, OBJ or LIB files), no personal saves, no local databases and no secrets.
You need your own legally dumped games and your own tool installs to use these tools.

## Showcase Video (English)

[![Watch SAUD Universal Recomp Showcase (English)](docs/showcase_preview.gif)](https://alswylhswd305-pixel.github.io/saud-tools/)

**[Click here to watch the full HD video with audio directly in your browser](https://alswylhswd305-pixel.github.io/saud-tools/)**

## Contents

| Folder | What it is |
|---|---|
| `SAUD_Universal_Recomp/` | The universal PS3 auto-converter built on ps3recomp: pipeline (`saud/`), HLE pack, game profiles, runtime layer sources, system UI, knowledge base, docs and tests. Per-game working folders (for example `NPUA80480/`) are excluded. |
| `SAUD_Universal_Recomp/tools/` | Small stand-alone tools: `fps_detect.py` (frame-pacing detector), `tail_catcher/` (hang watchdog source), `rpcs3_compare/` (compare a PC build against an RPCS3 reference: captures, draw lists, frame matching), `diagnostics/` (SAUD Diagnostics: the Geometry/Audio radar report viewer; original generated with ChatGPT, fixes and adapter by Claude - see `tools/diagnostics/CREDITS.md`). Full list: [`docs/TOOLS.md`](docs/TOOLS.md). |
| `sfauto-tools/` | Strikeforce automation, diagnostics, coverage, frame-monitor and recovery tools (including `saud_recovery/`). |
| `SAUD_Strikeforce_Game/` | Launcher and helper scripts for the Strikeforce native build (scripts only). |
| `ps3recomp-v020-test-launchers/` | Root `PLAY_*.bat`, `SAUD_RECORDER*.bat`, build and capture `.ps1` scripts and notes from the ps3recomp v0.20 test workspace. |
| `strikeforce-recomp-repo/` | The Strikeforce on ps3recomp method: overrides, patches, docs and tools. |
| `nid-autolink/` | NID auto-link helper: maps the system functions a game imports to ps3recomp implementations and generates logging stubs. |
| `patches/ps3recomp_saud.patch` | Saud's local modifications to ps3recomp as one patch (see Attribution). |
| `SAUD_WO3U_Unlimited_FPS_Fix/` | Unlimited FPS fix for Warriors Orochi 3 Ultimate: `src/`, `tools/`, `tests/`, `research/`. |
| `SAUD_S10/` | SAUD S10 local multi-agent assistant (agents, core, tools, tests, installer). |
| `SAUD_Recomp_Doctor/` | Small recompilation health-check helper. |
| `vscode-extensions/` | VS Code extensions: `saud.aldad` (Aldad language support), `saud.codesteps`, `saud.python-arabic`. |
| `aldad/` | Local Aldad programs and pages (Aldad is an Arabic-keyword programming language, so these files contain Arabic by design). |
| `tools/` | Stand-alone diagnostic tools added 2026-12-05, one folder each: `frame_pacing_doctor/` (finds why a game stutters: game frames vs screen refresh, one variable per test; plus a converter for our frame logs), `load_trace_doctor/` (measures stage loading: file loads, SPU jobs, stalls, a colour timeline; measures only, never fixes; F10 menu patch included), `geometry_radar/` (newer radar helpers: `radar_pairs.py`, `radar_union.py`, camera-matched missing-object counts), `hang_tools/` (`hangcatch.ps1`, `hangcatch_sw3z.ps1`, `sf_hang_watchdog.ps1`: catch a frozen game and report which thread waits), `sfauto/` (the original explore-and-feedback loop, current version), `frame_tools/` (frame-pacing runs, thread sampler, SPU/frame correlation, input-replay recorder). |
| `VoiceLab/` | Voice generation and QA scripts only (no models, environments or audio). |

## How to help

This project is bigger than one person. You can help even if you are new. In simple words:

1. **Try it and tell us what broke.** Run the tests (`cd SAUD_Universal_Recomp` then `python -m unittest discover -s tests -p "test_*.py"`). Open an issue with what you ran and the last lines of the log.
2. **Make the docs clearer.** Start with [`SAUD_Universal_Recomp/START_HERE.md`](SAUD_Universal_Recomp/START_HERE.md). If a word or a step confused you, fix it.
3. **Pick a small task.** See [`docs/GOOD_FIRST_ISSUES_DRAFT.md`](docs/GOOD_FIRST_ISSUES_DRAFT.md).
4. **Share what you learn about a game** (what froze, what was missing, what fixed it) as a text note with log lines. No game files, ever.

Please read [`CONTRIBUTING.md`](CONTRIBUTING.md) first. The big rules: no game files, firmware or keys; no RPCS3 or other GPL code copied in; no personal data; no binaries. By contributing you accept [`CONTRIBUTING-CLA.md`](CONTRIBUTING-CLA.md) (this is what keeps the AGPL + commercial dual licence possible; you keep your copyright).

A list of every tool with one line each is in [`docs/TOOLS.md`](docs/TOOLS.md).

## Attribution

* `patches/ps3recomp_saud.patch` is a diff against [sp00nznet/ps3recomp](https://github.com/sp00nznet/ps3recomp)
  (MIT License, copyright its authors). The base commit is recorded in the patch header.
  Apply it inside a checkout of that commit with `git apply patches/ps3recomp_saud.patch`.
* Diff files under `SAUD_Universal_Recomp/knowledge/strikeforce/diffs/` are also diffs of ps3recomp sources and remain under that MIT licence.
* Game names are used only to identify compatibility targets. All game content and trademarks belong to their owners.

## License

The author's own work is **dual-licensed**:

- **GNU AGPL v3.0 or later** for free use by individuals and for open-source use (see `LICENSE` and `NOTICE`). If you distribute a modified version or run it as a network service, you must share the corresponding source under AGPL.
- A **commercial licence** is required for companies (and others) that want to use the work in proprietary products or without AGPL obligations. See `COMMERCIAL-LICENSE.md`. That file is a notice only, not the contract. Contact: https://github.com/alswylhswd305-pixel

Contributors agree to [`CONTRIBUTING-CLA.md`](CONTRIBUTING-CLA.md) so the work can stay dual-licensed.

Patches and files that modify or derive from ps3recomp, including `patches/ps3recomp_saud.patch` and `SAUD_Universal_Recomp/knowledge/strikeforce/diffs/`, keep ps3recomp's MIT license. These licences grant no rights to any game, its data, PS3 firmware, or any trademarked material belonging to its owners.
