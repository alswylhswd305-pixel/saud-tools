# Strikeforce completion status (generated 2026-11-30 01:18 by `saud pipeline report`)

Every number below is computed from files on disk (logs, test results, reports, Fix DB). PASS needs measured evidence.

| area | measured | evidence | status |
|---|---|---|---|
| PPU native | reachable functions 11,772 / 11,772; function pointers 6,044 / 6,044; run-time PPU fallbacks 0 | tools/out/STATIC_COVERAGE_20261129.md | PASS (static + runtime) |
| SPU native | 41 framework programs lifted; fallback sites ever seen 1, not native in newest lift 0 | play_logs (all sessions), fixN27 lift reports | PASS in candidates n24+/n26 |
| SPU missed entries (static) | 11 Ghidra-confirmed entries in 10 programs seeded; equivalence 1.84 M trials, 0 mismatches | tools/out/GHIDRA_SPU_CROSSCHECK_20261129.md, fixN27_ghidraseeds/equiv_summary.txt | in candidate n26 (gate PASS) |
| Shader cache | 79 persistent shader cache entries; first-battle misses 0 since n22 | shadercache1812/, STABILIZATION s.45 | PASS (route tested) |
| Missions (story 0-47) | 47 / 48 pass, 1 inconclusive, 0 fail; all quests tried 49, pass 48 of 145 named | battle_bench/*_sweep*/sweep.jsonl | PARTIAL (48-144 not swept; missions entered + 45 s fight, not won) |
| Bosses | quest 26 (Lu Bu) loaded; no boss-specific completion test | sweep q026 | OPEN |
| New player (empty save, name entry) | name entry auto-answered 'Saud' 87x until n30; native text entry built (n30), not run in game | Fix DB sysui.osk-name-entry-autoanswered | OPEN (test pending) |
| Existing save | every automated session starts from a sandbox copy of the operator's save and reaches the village | sweeps | PASS |
| Controllers | SDL3 Xbox Series X used in operator session; DualSense/DS4 mapped but not tested with hardware | release_n22_20261129-191053 | PARTIAL |
| Keyboard + mouse | automated functional test: FAIL (20261130-011004_kbm_test); automatic device switching built (n28) | battle_bench/*_kbm_test/kbm.md | OPEN |
| Button prompts | 6 button textures identified (Cross x3, Triangle, L1, R1); replacements made 0; 37 inline icon codes decoded | ui_work/texdump_n27, docs/STRIKEFORCE_BUTTON_PROMPTS_EVIDENCE_20261129.md | OPEN |
| Offline | game sockets seen 0 over 45 measured runs; NP offline, network dialog auto-cancelled | run_log [offline] lines, Fix DB offline.* | PASS |
| Performance 4K 60 fps | gates (crowd fps = median of runs, >= 59.5): NATIVE_N22: verified; NATIVE_N24: verified; NATIVE_N26: verified | saud pipeline gate | PASS (measured builds) |
| 120/144 fps | not available: simulation steps once per presented frame; VRR mode offered | DEFINITIVE_EDITION.md | OPEN (design limit) |

## Open problems, ranked (severity first, then how many other items they unblock)

- **P1** New player path untested in game (name entry native in n30) -- blocks the release criterion 'new + existing player pass'
- **P1** Button prompts not replaced -- needs dumps of the remaining icons (tutorial run) + replacement sets
- **P2** Keyboard/mouse automated test not passing yet -- replay desync before the test; retry queued on n28
- **P2** Missions 48-144 (requests, duels, specials) not swept; bosses not completed -- sweep tool fixed; run per category
- **P2** Candidate builds n24-n30 not promoted; 4K crowd 59.2-59.6 on n24/n26 vs 59.7-59.8 on n22 -- n22-vs-n24 A/B queued
- **P3** 120/144 fps needs render/logic decoupling inside the game's update -- research item

## Release checklist

| item | status | evidence |
|---|---|---|
| Missions 0-47 load + run (story) | **INCONCLUSIVE** | 47/48 load and run 45 s at 4K 60 fps, 0 interpreter; quest 26 selection flaky |
| Missions 48-144 load + run | **INCONCLUSIVE** | 1 of 97 tried |
| Mission COMPLETION, rewards, unlocks | **NOT IMPLEMENTED** | no automated victory test yet (load + 45 s fight only) |
| Bosses defeated | **NOT IMPLEMENTED** | boss stages load (quest 26 Lu Bu); no defeat test |
| Campaign progression to an ending | **NOT IMPLEMENTED** | no end-to-end campaign run |
| Shops, upgrades, inventory, characters, weapons | **NOT IMPLEMENTED** | no automated test |
| Cutscenes / movies | **INCONCLUSIVE** | opening logo movie plays in every run; story movies not checked one by one |
| New player from empty save (name entry, tutorial) | **INCONCLUSIVE** | native text entry built (n30/n31); empty-save run pending |
| Existing save loads | **PASS** | every automated session loads a sandbox copy of the operator's save |
| Native PPU / SPU execution | **PASS** | 11,772/11,772 reachable PPU functions; 0 open SPU fallback sites in all session logs |
| 4K rendering, 60 fps | **PASS** | gates: NATIVE_N22 verified, NATIVE_N24 verified, NATIVE_N26 verified |
| Shader stutter | **PASS** | 0 pipeline misses in first battle since n22; logo movie hitch only |
| Anisotropic filtering 16x | **PASS** | SF_ANISO=16, ~0.1 ms GPU; not yet in the settings window |
| Anti-aliasing / FSR / DLSS / XeSS / HDR / ultrawide | **NOT IMPLEMENTED** | separate graphics track |
| Frame generation 120/144 fps | **NOT IMPLEMENTED** | design recorded (Fix DB timing.highfps-frame-generation-plan) |
| Audio (ATRAC3 via at3.dll) | **PASS** | n31 mix healthy, same as n24/n26 |
| Keyboard + mouse | **INCONCLUSIVE** | move/camera pass; menu confirm/cancel check FAIL (20261130-011004_kbm_test) |
| Key binding configuration / mouse sensitivity UI | **NOT IMPLEMENTED** | SF_MOUSE_SENS env only |
| Controllers (Xbox / DS4 / DualSense) | **INCONCLUSIVE** | Xbox Series X used in operator play; DS4/DualSense untested with hardware |
| Dynamic button prompts | **NOT IMPLEMENTED** | texture swap built (n27+), 6 icons identified, 0 replacement sets |
| Native name entry | **INCONCLUSIVE** | built (n30/n31); in-game run pending |
| Atomic saves | **INCONCLUSIVE** | built (n31); interrupted/disk-full/corrupt tests pending |
| Offline operation | **PASS** | 0 game sockets over 45 measured runs |
| Settings window (resolution, modes, graphics, input, audio, backups) | **INCONCLUSIVE** | launcher has render scale, display mode, filter, VSync/VRR, controllers, dead zone, backups; no AF, bindings, audio, refresh rate |
| Licensing: LGPL decoder separated + package | **PASS** | at3.dll, notices, source zip (n31); EULA clause is the owner's |

Totals: {'PASS': 8, 'FAIL': 0, 'INCONCLUSIVE': 9, 'NOT IMPLEMENTED': 8}. Release gate: OPEN (every essential line must be PASS).

## Fix DB

```
{
 "bug/candidate": 1,
 "bug/verified": 2,
 "compatibility/info": 1,
 "compatibility/verified": 4,
 "conversion/candidate": 3,
 "conversion/verified": 1,
 "failed_experiment/info": 1,
 "graphics/info": 2,
 "graphics/verified": 3,
 "performance/info": 1,
 "performance/verified": 2,
 "test_result/verified": 3,
 "tool/info": 1,
 "tool/verified": 1
}
```
