# Claude Prompt: Fix the 12 Genuine Red Gaps (Try & Rollback)

## Goal
Close the **12 genuine Red items** reported by the SAUD Code Alignment & Link Verifier on Samurai Warriors 3 Z (`BLJM60313`), so each one becomes an honest Green (real behaviour, real registration, real lift). Do **not** paint anything Green with a fake `CELL_OK` or by relaxing the verifier.

Work on an **isolated copy** of the project (for example `live_demo_SW3Z` or a new work folder). **Do not modify** `C:\Users\souds\Documents\Codex\SAUD_PS3_AutoConverter_work\BLJM60313` (Claude’s live conversion tree).

## Try & Rollback (mandatory)
1. Before editing a file, copy it to a sibling backup named `<file>.bak_YYYYMMDD_<short-tag>` (never overwrite an existing backup).
2. Make **one logical change** (one NID, or one SPU finder fix) at a time.
3. Re-run the tests or stages that already passed. If anything that previously passed now fails, **roll back that change from the backup**, leave a short note about why it failed, and continue with the next item. Do not stack a broken fix on top of another.
4. Do not break existing passing conversion / lift / build stages, existing unit tests, or already-Green verifier items.

## The 12 genuine Red items

### A. Nine missing firmware NID handlers
These are **not** registered in the runtime, `ppu_hle_nids.cpp`, or the project packs, and they are **not** in the linked `.map`. Implement a real handler (or an honest documented stub where that is the correct contract) and register it so the verifier can see the symbol.

| # | Module | NID | Symbol | Honest fix |
|---|---|---|---|---|
| 1 | cellGcmSys | `0x3A33C1FD` | `_cellGcmFunc15` | Undocumented libgcm internal, often used around init. Implement from the public/observed contract (do **not** copy RPCS3 source). |
| 2 | sys_fs | `0x3140F6E1` | `cellFsSetIoBuffer` | Host I/O does not use a guest cache buffer. A documented “ignore buffer, return `CELL_OK`” stub is acceptable if that is clearly stated. |
| 3 | cellSysutil | `0x3E22CB4B` | `cellMsgDialogOpenErrorCode` | `cellMsgDialogOpen` / `Open2` already exist. Add the ErrorCode variant that formats the system error and reuses the existing dialog. |
| 4 | cellSysutil | `0x4DD03A4E` | `cellSaveDataListAutoSave` | `savedata_list_auto(is_save, ...)` and `cellSaveDataListAutoLoad` already exist in `cellSaveData.c`. Add the public `ListAutoSave` wrapper (`is_save=1`) and register it. This is a real save-path fix. |
| 5 | sceNp | `0xDDCE7D15` | `sceNpScoreGetBoardInfoAsync` | Sibling of the ranking-async handlers already in `sceNpScore.c`. For a PC build with no PSN, complete the async with the documented offline/not-supported error — never a silent fake success. |
| 6 | sceNpTrophy | `0x48BD97C7` | `sceNpTrophyAbortHandle` | Init / CreateHandle / DestroyHandle already exist. Add a real abort of an in-flight handle (or the documented `SCE_NP_TROPHY_ERROR_ABORT`). |
| 7 | cellGame | `0x2A8E6B92` | `cellGameGetDiscContentInfoUpdatePath` | Write the disc/update content path (the already-mounted `/dev_bdvd/...` or equivalent). Other `cellGameGet*` functions are already linked. |
| 8 | cellResc | `0x0D3C22CE` | `cellRescSetWaitFlip` | Wait on the existing `cellResc` flip status (`GetFlipStatus` / `SetConvertAndFlip` / `GetLastFlipTime` are already linked). |
| 9 | sysPrxForUser | `0x42B23552` | `sys_prx_register_library` | Syscall 486 exists in the LV2 table, but this **NID** is not registered. Hook the import (NID-to-syscall trampoline or a real HLE register_library). |

### B. One SPU program treated as “unsupported” because of data-as-code
| # | Item | Exact fix |
|---|---|---|
| 10 | SPU `e5ce16a70a3d` (9,844 bytes, image `509403498`) | The lifter already emitted **151 functions**. The 31 “unsupported” `.word` values are **not** SPU opcodes: they are fill (`0xA5A5A5A5`) and ASCII (`JOBC`, `RT Ver13`, `_exit() is not implemented`, …). Stop the function finder / lifter from lifting header/rodata as code, then mark the program registered. No new opcode decoder is required for this program. |

### C. Two missed overlay PCs
Overlay `ovl_B8875829232207BA_main` (image id `701064400`) is already lifted, but these runtime-captured PCs are **not** function entries:

| # | Capture | Nearby evidence | Exact fix |
|---|---|---|---|
| 11 | img `701064400` pc `0x16520` | Nearest lifted function is a 4-byte stub `0x16510`–`0x16514`. This PC is after it. | Seed the SPU function finder with this captured PC (and follow fall-throughs), then re-lift the overlay. |
| 12 | img `701064400` pc `0x166D0` | Function `0x166C0`–`0x166D0` ends exactly here; the successor was never created. | Same: seed `0x166D0` as an entry / follow the successor, then re-lift. |

## What is already Green (do not regress)
The verifier now recognises already-linked runtime handlers, the `strikeforce_movie.inc` table, project extensions, overlay/module coverage, exact capture PCs, and ICF-folded `.map` addresses. Do **not** undo those recognisers and do not break those already-Green items.

Two overlay parts must stay Yellow until their leftover bytes are explained or verified (`ovl_..._ov0` 28,456 / 29,984 and `ovl_..._ov1` 49,404 / 49,408). Do not rubber-stamp them Green.

## Hard safety rules
- Zero deletions. Never delete files, backups, saves, or previous build outputs.
- Do **not** modify `C:\Users\souds\Documents\Codex\SAUD_PS3_AutoConverter_work\BLJM60313`.
- Do **not** modify `SAUD_Strikeforce_Game`, `sfauto\exe_copies\rc17\MyGameRecomp.exe`, `LINKFILE`, Arabic translation files, personal saves, `WO3U.exe`, or `stable_backups\LOCKED_hidden_menu_v1.4.3_2026-12-01`.
- Do **not** stop or disrupt running `claude` processes or active builds.
- Keep all player-facing / tool UI text in **English**.
- No fake `CELL_OK` stubs whose only purpose is to inflate the Green score.

## Verification
After each accepted fix, re-run (on the isolated copy, not Claude’s live tree):

```
python -m unittest tests.test_link_verifier
python -m saud.link_verifier "<isolated-work-dir>"
```

## Required final report
1. Which of the 12 items are now genuinely Green, and which are still Red, with the reason.
2. Exact files changed, with a one-line description each, and the backup names.
3. Any change that was tried and rolled back, and why.
4. Unit-test results and the new measured Green / Yellow / Red counts on the isolated copy.
