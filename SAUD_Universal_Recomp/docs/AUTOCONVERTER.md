# SAUD PS3 AutoConverter

One window, one button: pick a PS3 game (ISO or folder holding `PS3_GAME`), press **Convert**.

- Start: `SAUD_Universal_Recomp\SAUD_PS3_AutoConverter.vbs` (no console) or `SAUD_PS3_AutoConverter.bat` (console, shows Python errors).
- Engine without a window: `python -m saud convert <ISO or folder> [--work DIR] [--max-attempts 3] [--budget-min 480] [--test-seconds 90]`
- Fix memory: `python -m saud fixmem stats | list [--status proven] | show ID | seed | match LOG --stage run_test`

## Stages (each wraps an existing tool)

| Stage | Tool | Output |
|---|---|---|
| preflight | toolchain paths (Strikeforce `build.ps1` toolchain), disk, running games | `toolchain.json` |
| analyze | read-only ISO9660/folder reader, PARAM.SFO, SELF header | `analysis.json` |
| extract | copies EBOOT.BIN + executables (sha-256 checked) | `input/` |
| decrypt | plain ELF / `unfself.py` (debug fSELF) / `supplied/EBOOT.elf` / the owner's RPCS3 `rpcs3.exe --decrypt` on a work copy; every ELF validated against the SELF's plaintext ELF + program headers | `elf/EBOOT.elf` |
| load | `ps3recomp/tools/ppu_loader.py` | `out/EBOOT.*.json` |
| project | `ps3recomp/templates/project` (target `SAUD_PS3_<TITLEID>.exe`) | `project/` |
| lift | `ppu_lifter.py --functions --hle-stubs` + `gen_hle_nids.py --all` | `project/recompiled/` |
| spu | `build_spu_workloads.py --input ELF` | `project/spu/` |
| build | vcvars64 + cmake + ninja + clang-cl | `build/SAUD_PS3_<TITLEID>.exe` |
| run_test | one sandboxed boot (own hdd0/hdd1/gamedata under `sandbox/`), time-boxed, milestones elf_loaded > guest_running > hle_calls > spu_images > gcm_init > window > flips. PASS = launched, alive at the end, gcm_init + window, no FATAL | log + verdict |
| features | only after run_test PASS: SAUD feature layer of Strikeforce rc18 (runtime components only: `rsx_d3d12_backend.c` + 15 patches = F10 Options menu, native 4K, HDR, FPS limit, display modes; `cellPad.c` + 6 patches = controls/KBM/bindings; OSK, atomic saves, at3.dll audio) rebuilt from the same patch chains (`saud.builder.prepare_source`) into `build_features/`, then a boot test with it. Failure keeps the base build (verdict COMPLETE_BASE_ONLY) | `build_features/` |
| system_ui | opt-in (`--system-ui` or the GUI box), only after run_test PASS: the same project built again into `build_system_ui/` with the SAUD System UI build extension (`system_ui/`, a PORT_EXTENSIONS module: Quick Menu on F10/Guide, settings, exit, message dialogs, keyboard dialog, save view, trophy toasts), then a headless boot test with it (needs `[saud-sysui] ready`). Writes `PLAY_<TITLEID>_SystemUI.bat`; `build/` and `PLAY_<TITLEID>.bat` are not touched. Failure keeps the base build (COMPLETE_BASE_ONLY) | `build_system_ui/` |

An EXE alone never counts as success: the verdict is COMPLETE only after a real launch passes the boot test.

## Doubling law + novelty ladder (from sfauto `explore`)

When run_test fails and the fix memory has no automatic fix, the engine runs the sfauto explorer logic once per run:
doubling rounds of 1, 2, 4 boots with mutated runtime switches (only switches that exist in the shared runtime:
`PS3_GAME_FREE_SPACE_RAW`, `MSGDIALOG_ANSWER`, `MSGDIALOG_AUTODISMISS_MS`, `PS3_HLE_UNRESOLVED`, `SPU_INTERP_UNLIFTED`,
`SPU_INTERP_MISS`). Novelty = sfauto's own `signature()` set difference (imported unchanged from `sfauto/sfauto.py`).
A switch set is adopted only if it reaches MORE boot milestones than the failing baseline in two separate runs; it is then
stored as a game-specific fix (`explore-*`) and the normal proof rule applies. The ladder is kept in `state.json`.

## Generic vs game-specific fixes

Every memory entry has a scope: `generic` (any game) or `game:<TITLE_ID>`. The engine offers a game-specific fix only to its
own game; once it is proven on two different games it is promoted to generic automatically (`FixMemory.promote`).
Strikeforce-only signatures (`profiles/strikeforce/signatures.json`) are stored as `game:BLUS30471`.

## Engine layers reused from the Strikeforce STABLE build (n22), for every game

* **HLE pack** (`hle_pack/n22/`, MANIFEST.json): the 16 HLE override files compiled into the stable build's `stubs_bundle.obj`
  (built from `sfauto/fix1804_sys/src/stubs_movie.cpp`, resolved in that build's include order fix1804_sys -> fix1797 -> port),
  incl. the real cellSail movie player (Media Foundation + ATRAC3plus) + `saud_missing_hle.inc` (SW3Z: cellSailPlayerSetParameter,
  SJISstoUTF8s, l10n_get_converter, l10n_convert_str via Windows code pages; NIDs checked against their name hashes).
  The first snapshot `hle_pack/*.inc` (from port/stubs.cpp) is superseded and kept.
* **Runtime layer** (`runtime_layer/`, 12 objects): the patched runtime objects the stable link places in front of the SDK
  library (cellSpurs, spu_workload, spu_channels, ppu_sysprx, cellGcmSys, cellAudio, cellAtrac, rsx_*, d3d12 backend, PSO
  library, cellPad). Game-specific SPU objects excluded.
* **SPU**: run-time SPU programs are dumped (`SPU_DUMP_MISS`) and lifted; programs rejected only for data words in .text are
  registered by the engine (`saud_partials/`); overlay programs are lifted part by part (`saud.spu_overlay`, generalised from
  Strikeforce N4) and registered as signature-verified overlay regions.

## Tests

* `run_test` (boot): PASS = alive at the end of the window, graphics initialised, frames presented (`[sf-frame]`/`[D3D12 drops]`
  counters) and at least one screenshot with content. A window alone or a flat colour is not a boot.
* `play_test` (240 s, sandbox): closed-loop input through `PAD_FILE` (CIRCLE confirms on Japanese/Asian releases, CROSS
  elsewhere, START every third press, a press only when the screen did not change), screenshot every 4 s; criteria reported one
  by one: graphics, controls, audio (`AUDIO_PEAK`), saves (sandbox files written), stability (BootWatch), speed (fps / frames
  over 33 ms), battle (heuristic: >= 300 draws per frame). Stage PASS needs graphics + controls + stability.
* `features` (SAUD layer of rc18: F10 menu, 4K, HDR...) is OFF by default (owner priority: whole game first).
* Every test boot sets `MSGDIALOG_ANSWER=yes` (the runtime's own default answer, written out) and `SAUD_SETTINGS_OFF=1`: an exe built with the SAUD System UI then keeps every dialog on its automatic answer and ignores saved player settings, so `run_test` / `play_test` stay unattended. The base exe behaves exactly as before (unset = yes; `SAUD_SETTINGS_OFF` is read only by `system_ui/`). See `system_ui/README.md`.

## No deletion

The engine never deletes files: a "clean rebuild" opens a new build folder (`build_2`, `build_3`, max 4), RPCS3 decrypts
into a new folder per attempt, logs and reports are new files per run.

Work folder: `Documents\Codex\SAUD_PS3_AutoConverter_work\<TITLE_ID>\` (state.json, logs, reports). Convert again on the same
game resumes: passed stages are kept (preflight always re-runs).

## Diagnose -> fix -> retry (bounded)

After a failing attempt the engine matches the whole log (repeated lines collapsed) and exit code against the fix memory
(`db/autoconvert_memory.sqlite`), best first: proven on this game > proven elsewhere > candidate > open; failed fixes are not
retried. It applies the first automatic fix not yet tried for that stage, re-runs the stage and records the outcome:

- **proven**: the re-run passed and the signature is gone (evidence = the passing log). Only the engine writes this.
- **failed**: the signature is still there. **inconclusive**: signature gone but the stage still fails (the failure moved).

Limits: `--max-attempts` per stage (default 3), `--budget-min` per run (default 480), per-stage time limits
(`DEFAULT_TIMEOUT`), at most 2 rewinds per run (a run-test fix that needs lift -> build again). Unknown failures are stored
as `learned-*` entries (status open) so the next game recognises them. On a stop the engine writes
`reports/<run>/report.md` + `report.json` (stage, error, evidence logs, what was tried, memory entries, next steps) and
`reports/LATEST_report.md`.

Automatic fix actions: halve build jobs, add a compiler flag (`/bigobj`), clean the work build folder, force clang-cl,
double a stage time limit (max x4), set a runtime env switch, point `PS3_DEV_FLASH` at the owner's firmware, re-lift with
HLE stubs + regenerate the NID table.

## Seed (2026-12-02)

33 entries: 20 engine rules (ps3recomp troubleshooting guide + Strikeforce build/run practice) + 13 generic signatures of the
Strikeforce symptom library (`knowledge/signatures.json`, linked to Fix DB keys; `proven_on=BLUS30471` when the Fix DB
record is verified with evidence). Fix DB prose symptoms are not auto-converted into patterns (word patterns matched healthy
logs).

## Safety

- The source is opened read-only; its size+mtime are checked unchanged at the end of every run (reported).
- The engine refuses to write inside `sfauto`, `stable_backups`, `port`, `vfs`, `play_cwd`, `play_logs` (`is_protected`).
- run_test is DEFERRED while any `MyGameRecomp.exe` / `rpcs3.exe` / `SAUD_PS3_*` runs; RPCS3 decrypt is DEFERRED while RPCS3 is open.
- Only processes the engine started are stopped (`taskkill /T` on its own child).
- RPCS3 (GPL-2.0) is used only as the owner's external tool at conversion time (owner request 2026-12-02); nothing of it is
  linked, copied or needed by the converted exe.

## Audio (2026-12-02, SW3Z)

* Root cause of the silent game: the KTGL mixer is the MultiStream SPU task. It loads `flashATRAC.pic` from `/dev_flash`
  into local store and branches into it. Without `PS3_DEV_FLASH` the load fails; without `SPU_INTERP_UNLIFTED=1` the task ends
  in its first millisecond. Nothing then writes the cellAudio port, `KslMsUpdater` waits forever on its SPURS event flag
  (the deadlock) and the KOEI movie, which waits for its sound, never ends.
* The fix memory already had both fixes (from Strikeforce) but never offered them: their patterns did not match the real log
  lines, and run-time entries were not offered to `play_test`. Fixed generically:
  * `STAGE_FAMILY`: every `run_test` entry also applies to `play_test`.
  * `unless_pattern` (schema 3): a symptom counts only when its cure line is absent (the SPU runtime prints the unlifted branch
    and THEN interprets it).
  * patterns now match `[fs] open FAIL '/dev_flash/...'`, `Multistream: atrac failed to load` and
    `branched into unlifted LS ... ending the job`.
* Run 20261202-082323: the engine matched both, batched them, re-ran play_test and recorded both as **proven** on BLJM60313.
* `play_test` measures audio as a core criterion, and movie sound separately (`audio (movies)`: PCM the movie player handed
  vs output peak while that movie played). The engine writes `[engine] play: audio silent` / `movie sound silent` summary lines
  into the test log so the fix memory can match them.
* Open: SW3Z movie sound (game music plays, movie PCM is handed and copied by the game, output stays 0): `play-movie-audio-silent`.
* Run-time loaded SPU modules are captured (`SPU_DUMP_UNLIFTED` -> `spu_unlifted/`) for a later native lift (Strikeforce N1
  method), so the interpreter can be removed in the performance phase.

## PC system services (2026-12-02, SW3Z)

* **Saves**: `cellSaveData` takes `PS3_SAVEDATA_DIR` (ps3recomp `libs/system/cellSaveData.c`, opt-in, backup
  `cellSaveData.c.bak_saud_20261202_savesdir`): every save directory lives directly in that folder
  (`saves/BLJM60313-PLAY0/PLAYDATA.BIN` + `PARAM.SFO`), no `dev_hdd0/home/00000001/savedata` account path, the files are the
  game's own. Test runs use `sandbox/saves`; the generated launcher uses `game\saves`. Unset = the old layout.
* **Launcher**: every run writes `PLAY_<TITLEID>.bat` in the work folder: VFS root = `game`, saves = `game\saves`, PC system
  data = `game\pc_data` (hdd0/hdd1/trophies), plus the run-time fixes the engine proved (state `options.env`), no test or
  diagnostic switches.
* **System dialogs** never wait for a person: `cellMsgDialog` answers yes/no prompts YES and OK prompts OK (`MSGDIALOG_ANSWER`),
  dismisses button-less notices after a deadline, and leaves progress bars to the game's own Close; `cellOskDialog` answers at
  once (`OSK_AUTO_TEXT`, else the dialog's initial text); `cellSaveData` lists are answered by the game's own callbacks (no
  XMB list). `play_test` reports every dialog (`dialogs`: opened, auto-answered, closed, left open = FAIL).
* **play_test** (judge 3): saves PASS = files written in the save folder AND `SAVE complete`; loads reported; a picture that
  presents no new frame for 30 s is FROZEN (stability FAIL, `[engine] play: picture frozen` in the log).

## Lifter fixes (2026-12-02)

* `discover_jump_tables`: the bound compare may test a zero-shift copy/mask of the index (`rlwinm r0,r4,0,16,31; cmplwi
  cr7,r0,0x3B4`). SW3Z func_00322104 (949 cases) was cut at 257 -> case 654 = unresolved indirect call -> battle load froze.
  Regression vector `test_bound_compare_on_masked_index` (fails on the old lifter). SW3Z: 2069 -> 2760 case targets.
* `write_if_changed`: explicit UTF-8 read/write; a file that cannot be decoded is rewritten (a cp1252 dash written by an
  earlier run aborted the whole lift).
* The engine re-lifts by itself when `ppu_lifter.py` / `ppu_disasm.py` change (`lifter_hash` in state.json) and keeps the last
  exe that passed a boot test in `build_kept/` before rebuilding.
* Backups: `ppu_lifter.py.bak_saud_20261202_jtalias`, `test_ppu_jumptables.py.bak_saud_20261202_jtalias`.

## No fake success (owner acceptance rule, 2026-12-02)

* Every engine test run sets `PS3_HLE_UNRESOLVED=fail` (not overridable by a learned switch): an import with no handler
  returns `CELL_ERROR_ERROR` (0x8001003F) instead of a fake `CELL_OK`. The runtime lists them in `cwd/unresolved_nids.txt`;
  `play_test` reports them as **unsupported functions** (NID, library, name, calls) and writes
  `[engine] play: unsupported function called: ...` lines (fix memory `play-unsupported-function`).
* SW3Z had 8 such imports (all now real): `SJISstoUCS2s` (`saud_missing_hle.inc`) and the SPURS job queue below.
* The doubling-law explorer no longer mutates `PS3_HLE_UNRESOLVED`.

## SPURS job queue that runs the jobs (`hle_pack/n22/saud_spurs_jq.inc`)

* The ps3recomp SDK `cellSpursJq.c` accepts jobs and marks them complete without running them; 7 of the 16 entry points SW3Z
  imports were not registered at all. SW3Z creates its job queue while loading a battle (thread `StageObjVFCull`).
* SAUD implementation: attributes (8 setters), `_cellSpursCreateJobQueue`, `Shutdown`/`Join`, `Port2Create/Destroy`,
  `_Port2PushJobListBody`, `Port2PushFlush`, `Port2Sync`. Jobs are queued in push order and run by one worker thread per queue
  through `spu_workload_dispatch_job` (lifted job binary, SPURS job ABI). Sync waits for every job of that port, Join for the
  drained queue. A job with no lifted code is counted as failed and logged `[saud-jq] UNSUPPORTED job ...`; the next
  Sync/Join returns `CELL_SPURS_JOB_ERROR_ABORT`. All 16 NIDs were checked against their name hashes.
* Raw job binaries dumped at run time (`spujob_<FP>_<SIZE>.bin`, not ELF) are lifted by `saud.spu_jobs` (wrap at LS 0,
  `spu_lifter --auto-functions`, registered by fingerprint); fix memory `run-spurs-job-unlifted` (automatic).

## Overlay programs: calls from MAIN into the overlay window (2026-12-02)

* `saud.spu_overlay` now applies Strikeforce N4's `patch_main_n4.py` generically: in the MAIN view the overlay window is
  zero-filled, so direct calls into it became placeholder functions that execute `stop 0`. Every placeholder inside the
  window becomes `ctx->pc = A; spu_indirect_branch(ctx)` (runs the resident overlay's verified lifted code) and its
  registry entry is removed. SW3Z's cloth program B8875829: 0x4000, 0x5C18, 0x8000, 0x97F8 (it halted with
  `[spu-depth] ... lifted call recursion` while a battle loaded).
* The engine re-runs the SPU stage by itself when the SPU conversion tools change (`spu_tools_hash` in state.json).

## Strikeforce analyzers run automatically (2026-12-02)

When `run_test` or `play_test` fails, stalls or freezes, the engine runs the reusable analyzers of `sfauto/tools`
(unchanged, read-only) on that run's log and attaches their findings to `report.md` (section "Analyzer results (ran automatically on the log)") and
`report.json` (`analyzers`): `sf_native_coverage` (native vs interpreted code, what is left to convert), `sf_stall_report`
(every slow frame with its cause; the play test records `FRAMELOG`) and `sf_audio_check` (silence, dropouts, clipping of
the final mix; the play test records `AUDIO_WAV`, ~160 MB per 420 s test). Inputs are hard links inside
`reports/<run>/analysis/`; outputs are written only there. Tools that need Strikeforce-only paths or switches the runtime
layer does not have (`sf_mtc_report` needs `[mtc]`, `lr_diff` needs `SF_HLE_LRLOG`, `audit_handlers`/`sf_hle_audit` read
`play_cwd`) are not run.

## Regression against Strikeforce (2026-12-02)

`tests/lifter_jt_regression.py` compares the jump-table decoding of the old and new `ppu_lifter.py` over a whole ELF:
Strikeforce BLUS30471 EBOOT.elf 307 dispatchers / 2390 cases, identical; SW3Z only bctr 0x322140 differs (257 -> 948,
0 old cases lost). The Strikeforce stable exes and backups were not rebuilt or touched. `cellSaveData.c`'s
`PS3_SAVEDATA_DIR` is opt-in (unset = the old path), so a Strikeforce rebuild behaves as before.

## Playing real battles (2026-12-02)

* `python -m saud.play_session start|press|stick|shot|bot|status|stop` drives one sandboxed instance of the converted game
  through the runtime's `PAD_FILE` (`mask n lx ly`: hold buttons for n pad reports, optionally with the left stick) with
  the engine's verified environment, takes PrintWindow screenshots, and runs a background fighter (`bot fight LX LY
  --foreground`: □□□□△ combos while walking; `bot idle`). `stop` ends only the process the tool started.
* `python -m saud.hoststack PID --map build/<exe>.map` suspends each thread of a running game for an instant, walks its
  stack with Windows' dbghelp StackWalk64 (x64 unwind data, no PDB) and names frames from the exe's link map (the project
  stage now links with `/MAP`; lifted PPU functions are `func_<guest address>`). Several samples tell a stuck thread
  (same stack) from a busy one.

## Battle freeze: run-time loaded SPU code modules (2026-12-02)

* Symptom (Challenge "Shibuki" at ~5 min, and the attract demo): frames stop, process alive. `saud.hoststack`: the main
  thread spins on `sys_ppu_thread_yield` in `func_004F6ABC` (`while (slot->state == 1) yield;`). The slot was held by the
  persistent battle task (SPU image 347837544), which called a code module it loads from EBOOT 0x6D7F30 into LS 0x220A0;
  the interpreted call ended the task (413 s old), so the slot stayed busy forever.
* Fix (generic, Strikeforce N1 generalised): the runtime already captures LS + DMA history at the first interpreted entry
  (`SPU_DUMP_UNLIFTED` -> `spu_unlifted/`). The SPU stage (`runtime_modules_from_captures` + `lift_ls_module` in
  `saud/spu_overlay.py`) rebuilds each module from its covering DMA GET (consecutive GETs contiguous in EA and LS are merged:
  flashATRAC M2 = 0x4000 + 0x3E80), lifts it at its LS address with every observed entry as a seed, turns calls out of
  the module into dynamic calls (`spu_indirect_branch`), and registers it as a signature-verified LS region. Fix memory
  `run-spu-runtime-module` (automatic). SW3Z: task module + both MultiStream flashATRAC modules lifted; audio verified.
  A first attempt lifted M2 from one GET only: MultiStream went silent (caught by the play test, voided, fixed).
* Job queue: several live queues (the 2-player split-screen demo creates two) now get distinct SPU numbers and job
  execution is serialised across queues (spurs_job.c keeps process-wide state for the last job).

## Verification run of the Audio Tool + System UI work (2026-12-02, runs 20261202-174409 and -175640)

* `python -m saud convert <game> --retest` runs `run_test` and `play_test` again even if they passed (fresh verification of
  the current exe); `--system-ui` adds the opt-in System UI stage.
* `play_test` judge 6: the driver does not press while a movie is playing (`[sf-movie] OpenStream` .. `REPORT (close)`,
  capped at 150 s), so every movie's sound is measured to its end (it used to skip the SW3Z opening after ~1 s).
* SW3Z results with `saud_cellAudio.obj` (double-notify fix + sf-1814 cap): gameplay audio PASS (peak 0.53), movie sound
  PASS (movie099 0.867 -> 0.287, opening movie097 0.959 -> 0.297, movie000 0.669 -> 0.110), stability / battle / speed /
  unsupported functions PASS; measured output latency 7.76 ms (was 13.95), 1.0 notify per block (was 2), movie GetFrame
  refusals 0.4% (was 48.9%). System UI stage PASS (opt-in build boots; headless dialogs unchanged); base build unchanged.

## Link verifier Red items closed (2026-12-02, isolated copy red12_SW3Z, run 20261202-211229)

Spec: saud/claude_12_red_fixes_prompt.md. Live tree BLJM60313 untouched; every edited file has a `.bak_20261202_red12` copy.
* Firmware handlers (real contracts, no fake CELL_OK): cellSaveDataListAutoSave (cellSaveData.c, ctx form for the 9th
  argument), cellMsgDialogOpenErrorCode (cellMsgDialog.c, shares Open2's dialog path), cellGameGetDiscContentInfoUpdatePath
  (cellGame.c, update folder or /dev_bdvd/PS3_GAME), cellRescSetWaitFlip (cellResc.c, satisfied by in-order RSX stream),
  sceNpTrophyAbortHandle (sceNpTrophy.c, later requests return ABORT), sceNpScoreGetBoardInfoAsync (sceNpScore.c, completes
  with SCORE_ERROR_NO_SERVER), cellFsSetIoBuffer (ppu_fs.cpp, fd checked), sys_prx_register_library (saud_missing_hle.inc,
  registry of well-formed export entries). _cellGcmFunc15 stays RED: undocumented, no call site in SW3Z, contract unknown.
* SPU: find_spu_functions.py seeds only words that decode as instructions and ends a function before data; spu_lifter.py
  stops the SPU (INVALID-OP) if code ever runs into data. SW3Z: e5ce16a70a3d and a7d44b01 (MultiStream) now registered
  with 0 unsupported; 39 other programs identical; Strikeforce: lifted ranges unchanged.
* Overlays: spu_overlay.capture_seeds turns verified spu_unlifted capture PCs into entries (B8875829 main: 0x16520, 0x166D0).
* Engine: SPU_STAGE_VERSION 4 (finder + disassembler hashed), runtime/libs source hash -> rebuild, NID table refreshed
  from current libs at every build, ctx handler cap 512 with an overflow warning.
* Result: verifier 35,088 GREEN / 71 YELLOW / 1 RED (was 35,077 / 71 / 12). Play test: all PASS except saves NOT_REACHED
  (same as the baseline) and speed FAIL from one 9 s no-frame stall while movie000 played ~20 s in (no earlier run played
  that movie that far; none of the new handlers was called). Open: A/B against the live exe (copy staged in
  red12_SW3Z/BLJM60313/baseline_exe) to tell a regression from a pre-existing stall.

## Honest verdicts, hang diagnosis, fix library, native renderer plan (2026-12-04)

* **Verdicts** ([saud-honest], Salem; reviewed): boot and play tests FAIL on a black screen after the first logo, <= 4 draws
  per frame, or rendered frames that stop after input; play items NOT_REACHED / NOT_MEASURED give `COMPLETE_UNPROVEN`, never
  COMPLETE. Review on 16 saved SW3Z play tests: same verdict as before on all 16 (12 pass; the 4 that fail were real
  deadlocks). Review fixes: (1) draws are counted only while no movie stream is open (a movie is 2 draws, a healthy test
  ending in a cutscene is not a hung game); (2) a FAILED criterion outside the core four (speed, saves, dialogs, movie sound,
  unsupported functions) also gives COMPLETE_UNPROVEN (run 20261202-211229 had speed=FAIL with play_test PASS).
  `SAUD_JUDGE_LENIENT=1` = the old rules.
* **Hang diagnosis** ([saud-hangdump]): `runtime_layer/src/saud_hangdump.c` is compiled into every game (PROJECT_LAYOUT 4)
  and dumps every guest PPU thread on demand (name, state, host thread, cia/lr, in-flight HLE call, syscall number r11 and
  arguments) from the runtime's own tables -- the shared ps3recomp runtime is not changed. `saud.hangdump` joins the dump
  with every thread's host call stack (lifted guest/SPU functions from the link map): BLOCKED / SPINNING in func_X /
  RUNNING, and what it waits for (syscall by name, HLE call, cellFs file path from the log). The engine runs it on a
  deadlock (before ending the game) and during a play test after 8 s without a new frame (max 3 per test):
  `logs/hangdump_<stage>_<run>_<n>.txt`, summary in the report notes. Manual: `python -m saud.hangdump PID --map EXE.map
  --trigger sandbox/hangdump_trigger.txt --dir logs/hangdump`. Off: `SAUD_HANGDUMP_OFF=1`.
* **Fix library** (`saud/fixlib.py`, `python -m saud fixmem library --check`): every fix-memory entry has a detector and a
  kill switch. `SAUD_FIX_OFF=<id,...>|all` stops the engine applying an entry (baseline on a new game and diagnosis), and for
  a compiled-in ("built-in") fix sets its own run-time switch (e.g. SAUD_JQ_OFF=1). 13 built-in run-time fixes registered
  with detectors checked on real logs; every passing boot / play test records which ones were active, per game.
  Check today: 76 entries, 75 with a verified kill switch (missing: the SPU finder data-word rule, needs a ps3recomp tools
  switch); 32 SAUD_*_OFF switches in the code are not library entries yet (mostly D3D12 backend fixes T121-T128).
* **Native renderer plan**: `docs/NATIVE_RENDERER_PLAN.md` (measured SW3Z baseline, phases with measured exit criteria).

## 2026-12-04/05: SW3Z freeze, fixed HLE priority, movie judge, audio drift (measured)

* **SW3Z freeze root cause** (bisect, runs A-C2): the generic LFQueue handler (`hle_pack/generic/saud_spurs_lfq.inc`)
  registered before the n22 pack and, with first-match dispatch, replaced the pack's `_cellSpursLFQueuePushBody`; the SPU
  job never released its work slot and the main thread spun in `func_004F6ABC`. Game fix `SAUD_LFQ_GENERIC_OFF=1`
  (fixlib `game-bljm60313-lfq-generic-off`) proven: 700 s, battles, 857 pushes through `[sf-lfq]`/`[sf-lfq2]`.
* **Fixed HLE priority** (`Engine._hle_priority`, project stage): pack register calls first, generic after
  (`SAUD_GENERIC_HLE_FIRST=1` = old order). Every NID with more than one handler goes to `project/hle_priority.txt`; a
  same-rank duplicate needs a declared winner in `hle_pack/MANIFEST.json` "winners", or the project stage fails.
  Verified on SW3Z with the game switch at 0 (run 20261204-233103): 857 pack pushes, 0 generic, all play checks PASS
  except saves (NOT_REACHED).
* **Movie sound judge**: "heard" needs >= 2 loudness samples, "silent" needs >= 5 (a 2.6 s movie with 2 quiet samples
  was a false FAIL). Re-judging 21 saved SW3Z runs changed exactly 2 results.
* **Audio drift** (`[saud-drift]` in `runtime_layer/src/saud_cellAudio.c`, kill switch `SAUD_AUDIO_DRIFT_OFF=1`, fixlib
  `builtin-audio-drift`): the QPC block pacer had no drift correction. A sound card ~12 ppm fast drained the device queue
  10.0 -> 4.7 ms in ~7 min (a pacer stall drops it at once), and from then on 6-13% of blocks went in on a nearly empty
  queue (stutter, cut-outs). Now the queue level of the first ~5.5 s is the target; while the 32-block average is
  > 0.5 ms under it, each block comes 1/32 block early (never a burst). SW3Z 900 s (run 20261205-002302): near-empty
  blocks 0 in all 180 windows (before: ~125 per 5 s after 440 s), queue avg 9.3-10.0 ms the whole run (before 10.0 ->
  4.7), 60 corrections = 10 ms in 900 s. Side effect: device-full waits 9,019 (5.3% of blocks; before 6-16), with no
  measured harm (port holes after 120 s: 0.4 per 5 s; before 0.2 and 2.5). Speed, pitch and block rate unchanged
  (187.5 blocks/s).
