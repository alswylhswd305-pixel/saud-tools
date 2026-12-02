# saud-tools

Public collection of the tools, scripts and documentation written by Saud Alsuwailih.

This repository contains **source code, scripts and documentation only**. It deliberately contains
no game data (no PKG, RAP, EDAT, SPRX, SELF, ELF, EBOOT, ISO or firmware files), no compiled
binaries (no EXE, DLL, OBJ or LIB files), no personal saves, no local databases and no secrets.
You need your own legally dumped games and your own tool installs to use these tools.

## Showcase Video (English)

Watch the English overview and showcase of **SAUD Universal Recomp**:

- [Watch / Download SAUD_Universal_Recomp_Showcase_EN.mp4](https://github.com/alswylhswd305-pixel/saud-tools/blob/main/docs/SAUD_Universal_Recomp_Showcase_EN.mp4) ([Direct MP4](https://raw.githubusercontent.com/alswylhswd305-pixel/saud-tools/main/docs/SAUD_Universal_Recomp_Showcase_EN.mp4))

## Contents

| Folder | What it is |
|---|---|
| `SAUD_Universal_Recomp/` | The universal PS3 auto-converter built on ps3recomp: pipeline (`saud/`), HLE pack, game profiles, runtime layer sources, system UI, knowledge base, docs and tests. Per-game working folders (for example `NPUA80480/`) are excluded. |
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
| `VoiceLab/` | Voice generation and QA scripts only (no models, environments or audio). |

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
