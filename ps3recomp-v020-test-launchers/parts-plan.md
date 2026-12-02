# Strikeforce port: plan by parts (finish each before the next)
Status 2026-11-26 06:00 (Kuwait time UTC+3). Test folder: C:\Users\souds\Documents\Codex\ps3recomp-v020-test

## Part 1: Graphics, first frame (CURRENT)
Done criteria: the game issues a flip with real draws (window title draws > 0), and a screenshot shows game pixels.
- [x] D3D12 window up on the RTX 5080. RSX FIFO runs: CLEAR_SURFACE commands, semaphore releases advancing. Window black, draws: 0.
- [x] SPURS LFQueue push and init overrides (strikeforce_lfqueue.inc): graphics SPU image 437063289 consumes work.
- [x] cellL10n UCS2stoUTF8s (strikeforce_l10n.inc): the dialog text now reads correctly.
- [x] Disc copied to vfs\dev_bdvd (8.74 GB, 67 files).
- [~] Boot dialog "insufficient free space… at least 1MB". sfauto found that SF_TROPHY_REQ=0 gets past it.
  Raising the reported free space (SF_FREE_KB) does not help. Root cause still open: trophy-install accounting. Each sfauto run has a fresh cwd, so the trophy-installed state never persists between runs.
- [ ] NEXT BLOCKER: main thread loops on `bctr to NULL from func_0007C008+0xD30, opd=0x00007190`.
  This is a call through a table that was never filled, right after `LoadModule(0x003B)` and the DrmIsAvailable/RegisterTrophy threads start.
  Find what fills 0x7190: an unknown sysmodule 0x003B, or an HLE call that fakes success without writing.
- [ ] Then: the first flip, draws > 0, and a screenshot.
- [ ] Lift SPU image 375200614 (overlapping PT_LOAD). RPCS3 ran 226 programs from it, the 2nd most-used image. Likely needed for real rendering and game logic.
## Part 2: Audio (after Part 1)
- cellAudio port and mixing. ATRAC3plus (cellAtrac) and Sail (movies). Point flashATRAC.pic at dev_flash. RPCS3 cache shows the SPU images in use.
## Part 3: Input
- cellPad mapped to XInput/keyboard. Plus sfauto input scripts, so later runs can reach menus and battles.
## Part 4: CPU/SPU completeness
- 78 missing NIDs (ranked by sfauto hits), 276 SPU programs from outside the EBOOT (firmware SPURS/taskset), and the 5,853 lifted entries RPCS3 has no label for (possible false starts).

## Tool: sfauto (test folder \sfauto, source on box /workspace/ps3recomp-study/sfauto)
Works: `run` (one run, parsed into findings.json), `explore` (doubling rounds 1,2,4,8 with an AFL-style corpus and novelty signature),
`feedback` (functions_add.json, insn_patches.json, overrides_todo.md), `harvest` (RPCS3 cache table).
Port knobs: SF_FREE_KB and SF_TROPHY_REQ (strikeforce_knobs.inc). Existing runtime knobs are also used.
Not yet: in-tool screenshots (file not written), lift_hooks coverage stage (needs a re-lift plus a 16-min rebuild),
file/function-level fuzzing (only env/override knobs so far), the `ai` step (needs a local OpenAI-compatible server, for example LM Studio; skipped when unreachable),
and automatic re-lift with --functions / --insn-patches (the files are produced, but the re-lift is still manual).
