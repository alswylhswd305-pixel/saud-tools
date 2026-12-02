# SAUD PS3 AutoConverter: development-cycle optimisation (2026-12-02)

Measured on Samurai Warriors 3 Z (BLJM60313), i7-14700F (28 threads), clang-cl 23, Ninja, runs 1-14 (state.json history).

## 1. Baseline (before)

| Step | Time | Note |
|---|---|---|
| PPU lift (ppu_lifter, 14,365 functions, 3.07 GB C++) | 289 s | once per game |
| SPU stage (41 programs) | 13-14 s | |
| First full build | 769 s | runtime + 63 lifted C++ files |
| Incremental build, stubs.cpp (HLE) changed only | 4-30 s | compile one file + relink a 219 MB exe |
| Build after the HLE pack added one include dir to the exe target | **638 s** | every lifted file recompiled (flags changed) |
| Boot test | 91-95 s | fixed 90 s window, even when the game was provably stuck after ~20 s |
| Explorer (doubling law, 7 boots) | ~7 min | |

## 2. saud_hle.dll: investigated, NOT adopted (measured reason)

The idea: HLE implementations in a versioned DLL with a stable ABI, so an HLE fix does not relink the game exe.

* The relink is not the cost: an HLE-only change rebuilds in **4-30 s** today (one object + link). A DLL saves seconds.
* The DLL would need a stable ABI for everything the HLE code touches: `ppu_context` layout, `vm_base`, `ps3_hle_register_ctx`,
  `guest_call`, `spu_lockline_*`, `rsx_d3d12_cpu_texture*`, `at3p_*`, `ppu_vfs_root`, `sf_lfq` helpers shared between `.inc`
  files. Every runtime change would need an ABI version check; a mismatch is a silent memory-corruption risk.
* The real cost was different: **compile flags**. Adding the HLE pack's include dir to the exe target changed the flags of the
  3 GB of lifted C++ and cost a 638 s full rebuild.

**Adopted instead:** the HLE pack (`stubs.cpp` + `hle_pack/n22/*.inc`) is compiled in its own CMake OBJECT target `saud_hle`
(own include dirs, the exe's defines/options mirrored, `$<TARGET_OBJECTS:saud_hle>` linked into the exe). HLE changes and HLE
include dirs never touch the lifted code's flags. New projects get it automatically (`options.hle_object_lib`); projects created
earlier (SW3Z) keep the old layout as the working fallback until their next full rebuild. A DLL stays possible later if HLE work
ever needs hot-reload without restarting the game; it is not needed for build speed.

## 3. Progress-aware deadlock detection (BootWatch)

Replaces "wait the full fixed window" with evidence:
* progress = a NEW file opened, a firmware function called for the first time, a new thread, an SPU program dispatched, a movie
  frame decoded, a frame with real draws (> 2) rendered;
* hard evidence = a cycle in the lwmutex wait-for graph (`[LWM-BLOCK] tid -> owner`), a SPURS event flag blocked >= 20 s, an SPU
  program dropped;
* DEADLOCK only when there was no progress for 30 s AND hard evidence exists (never a short fixed timeout); the test ends early
  with a screenshot and the wait chain in the report;
* still progressing at the end of the window (loading) -> the window is extended by 30 s, up to +90 s.
Unit tests: a wait cycle is a deadlock; a long load with new files is not; idle without evidence is only "stalled"; a redrawn
dialog (15 draws/frame) is progress.

## 4. Batched fixes

All applicable automatic fixes of independent kinds (`BATCHABLE`: HLE pack, runtime layer, SPU dump lift, data-word
registration, overlay lift, env switches, cflags) are applied before ONE rebuild; the pipeline rewinds to the earliest stage any
of them needs. Each fix is still recorded separately and proven separately: proven only if the stage passes AND its own
signature is gone; failed if its own signature is still there.

## 5. After (to be filled from the next SW3Z runs; nothing is claimed before it is measured)

| Step | Before | After |
|---|---|---|
| Play test when the game is stuck (SW3Z silent audio, run 20261202-082323 a1) | full 240 s window | **67.3 s** (BootWatch: no progress 30 s + SPURS event flag blocked) |
| Fixes per retry | 1 | **2** (run-spu-interp-unlifted + run-dev-flash-needed in one batch, both proven separately) |
| HLE change rebuild, new projects | 638 s when include dirs change | not measured yet (needs the next new game) |
