# inFamous (NPUA80480): lessons from the 2026-12-03 night session

Run: `20261203-010851` (report: `NPUA80480/reports/20261203-010851/report.md`). Times are local time (UTC+3, author's local time).

## 1. Fixed: the Bink SPU never received a command (generic SPU event queues)

- Symptom: "SP Movie Player" (tid 34) waited forever in `event_queue_receive(q=7)`. The PPU sent the command on port 5
  -> queue 6 (key `rdp5`, data1 `0x19DA2006`) and the Bink SPU (image 478648341, group `RADG5`) never answered on SPU
  port `0x35` (queue 7).
- Root cause: `sys_spu_thread_bind_queue` (syscall 193) was a silent CELL_OK stub, and nothing serviced
  `sys_spu_thread_receive_event` (SPU writes the spuq number to `SPU_WrOutMbox`, then `stop 0x110`, then reads
  {rc, d1, d2, d3} from `SPU_RdInMbox`). The lifted stop only unwound the function.
- Fix (clean-room, generic): bind/unbind table + stop 0x110/0x111 service (`saud_lv2_register.c`, change 2) called from
  `spu_stop()` (`saud_spu_channels.c`); 250 ms wait on a full queue for SPU user events. Off switch:
  `SAUD_SPU_RECV_EVENT_OFF=1`.
- Proof in the log: `[SPU] thread_bind_queue tid=0x2000 queue=0x6 spuq_num=0x72616435 -> 0x0` and
  `[saud-spuq] SPU 0x2000 receive_event spuq=0x72616435 q=6 -> rc=0x0 d1=0x19DA2006`.
- Same root cause is described upstream in open ps3recomp PR #859 (FMOD in Heavenly Sword), so this helps every game
  whose raw SPU threads receive events (Bink, FMOD, Wwise mixers).
- Lesson: a CELL_OK stub on a syscall that registers state (bind, connect, attach) is the first suspect when an SPU
  "never answers". Read the lifted SPU code around `stop 0x110` / `SPU_WrOutIntrMbox` before guessing.

## 2. Fixed: false "lwmutex wait-for CYCLE" deadlock alarm

- The boot watchdog kept every `[LWM-BLOCK]` forever. 39 of 39 blocks were followed by `[LWM-GOT]`, and two old,
  resolved waits in opposite directions were reported as a cycle. `BootWatch` now removes a wait when the same thread
  logs `[LWM-GOT]` on the same lwmutex.

## 3. Measured result (before -> after)

| | before (run 20261203-003105) | after (run 20261203-010851) |
|---|---|---|
| run_test | FAIL (false deadlock at 35.7 s) | PASS, alive 90 s |
| flips / rendered (run_test) | 120 / 4, draw_calls 0 | 840 / 216 |
| play_test D3D12 counters | not reached | flips 960, rendered 477, draw_calls 3,998,078 |
| movies | `splash_america.bik` opened, never advanced | splash played, game moved on to `tv_default_feed_2x2.bik` (title-screen TV feed), `[sf-1804] movie texture generation ON` |
| audio | none | PASS: max peak 0.5347, audible in 34/408 samples |
| controls | - | PASS (94 presses, screen changed) |
| graphics / stability / speed | - | FAIL: picture frozen 122 s from t=96 s; fps sample 2.08 (window title showed 0.6 fps later) |

## 4. Open: the corrupted, stretched-to-the-bottom picture (diagnosis, not fixed)

Evidence from `[DG-RTL]` / `[DG-DISP]`:
- One guest address is reused for a chain of render targets of different sizes inside one frame:
  `0x01AB8000` is recreated 1280x720 -> 1280x180 -> 512x288, `0x021C0000` 1280x720 <-> 256x256, plus 320x180 targets
  (a bloom / downsample chain). The backend keys offscreen targets by offset only, so each recreate throws away the
  previous contents.
- Every one of the 126 logged display draws used `vp=0,0 1280x720`, also while the bound target was 1280x180 or 512x288.
  The legacy D3D12 backend does not apply the guest viewport (known `d3d12_set_viewport` no-op). A pass that should fill
  a 1280x180 target is placed as if the target were 1280x720, and the later pass that stretches that small target over
  the screen samples it with the wrong extent, which gives the vertical stretch toward the bottom.
- The same targets are read back as `guest-upload(raw=0x1AB8000 ...)` (a CPU copy of guest RAM, `offrt_find=-1`)
  instead of the GPU copy of the render target, so the sampled data is stale or another size's data (garbled).
- Next fix to try (one change per build): apply the guest viewport/scissor per draw relative to the bound target size,
  key offscreen targets by (offset, width, height, format), and resolve textures at a known render-target offset from the
  GPU copy (`offrt`) instead of guest RAM.

## 5. Open: the freeze at t=96 s (next blocker)

- `[HOTREAD] GCM control spin: put=0x00013068 get=0x00083800 ref=0x0000025B (addr 0x20002008)`: the game waits on the
  GCM control register while `get` is past `put`. The command ring has wrapped (the game jumped back to the start of the
  FIFO) and the FIFO walker / get-put reporting does not follow the wrap. Check the JUMP/CALL handling at the ring end
  and the value written back to `get` and `ref`.
- `[spu-smc] NEW site #0 img=803694320 entry=0x00A2C`: one SPU entry still runs on the interpreter (speed).

## 6. Screenshots

- The engine's window capture (`*_client.png`) is all black (1 colour) even when frames render: a D3D12 flip-model
  swap chain is not captured by a window-DC copy. A desktop capture (`CopyFromScreen`) also showed black at 01:16
  because the picture was frozen black by then. Use the backend's own frame dump for evidence, not a window capture.

## 7. Open-source sources checked (licenses)

| Source | License | Used how |
|---|---|---|
| sp00nznet/ps3recomp (master e85647a) | MIT | read: bind_queue is a stub upstream too; open PR #859 confirms the receive_event gap |
| NoahBPeterson/ps3recomp, branch infamous/rebase-v0.13.0 (770660a) | MIT | read: bind table + stop 0x110/0x111 service idea; clean-room rewrite, no code copied |
| erikomis/infamous1-recomp (0a1485b) | MIT | read: firmware LLE route, full-SPU-queue retry idea; clean-room rewrite |
| bhuiyah/infamous2-recomp | MIT | cloned, not used yet |
| whompay/inFAMOUSreborn, WoofahRayetCode/inFAMOUS-US | no license | not read for code, nothing copied |
| DohmBoy64Bit/ps3-recomp-Agent-SKILL | no license | README read only, nothing copied |

## 2026-12-03 (afternoon) - runtime blocker work: results

### 1. "Freeze at t=96 s" - measurement artifact, not a GCM ring-wrap bug
- Root cause: the engine freeze detector (saud/autoconv.py, st_play_test) only advanced its flip counter from the
  `[sf-frame] flips=N` summary, which is printed every 300 flips. At ~1 fps that line takes >150 s to appear,
  so the detector declared a freeze although frames.csv shows continuous presents (old run: presents up to t=355 s).
- The `GCM control spin put<get` HOTREAD lines appeared only around t=22-25 s during one slow frame and were transient;
  the FIFO walker follows the wrap JUMP. cellGcmSys.c was NOT changed.
- Fix: autoconv.py now also counts data rows of the live FRAMELOG csv (frames_csv_presents) and accepts
  `[sf-frame]` or `[D3D12 drops]` flip counters (max wins). Backup: saud/autoconv.py.bak_20261203_pre_freezefix.
- New run: game alive and presenting for the full 175 s run (stopped by the test script), 0 HOTREAD spins.

### 2. Garbled / black screen - render targets keyed by offset only
- Correction: the earlier "126 display draws forced to 1280x720 viewport" reading was wrong. DG-DISP logs only draws to
  the display target, which really is 1280x720; the per-draw viewport already follows the guest rect.
- Root cause: the off-screen render-target cache (OffRT) was keyed by guest offset only. The game reuses one offset for
  several sizes in its post chain (0x01AB8000 as 1280x720, 1280x180, 512x288). The per-batch pre-pass recreated the slot
  for each size (with wait_for_gpu each time), so every draw rendered into the last-created size and textures fell
  back to stale guest-memory uploads.
- Fix (generic, runtime_layer/src/saud_rsx_d3d12_backend.c, `[saud-rtalias]`): render targets are keyed by
  (offset, width, height, format) with a sequence number; draws bind the exact slot, texture reads pick the slot whose
  size matches the texture (newest wins). Kill switch: SAUD_RT_ALIAS_OFF=1. Linked through MANIFEST.json and
  NPUA80480/project/saud_runtime_layer.cmake (backups *.bak_20261203_pre_rtalias); old exe kept as
  SAUD_PS3_NPUA80480.exe.bak_20261203_pre_rtalias.
- A/B on the same exe (livetest_20261203/aliasOFF_baseline_20261203-154711 vs rtalias_20261203-154222):
  - SAUD_RT_ALIAS_OFF=1: screen fully black at t=60/90 s.
  - rtalias ON: "Press the Start Button" and the inFAMOUS logo render, with orange particles/smoke; a textured
    city band at ~75-80% height. Render-frame CPU time 281 ms -> 98 ms per frame; no RECREATE lines.

### 3. Still open
- Background: most of the title background stays black and the city image shows only as a thin band. The title
  background is a movie texture (1024x512, fmt 0x85) on a 132-vertex mesh plus 168-vertex draws with a 1024x1024 shadow
  depth. Candidates: depth surfaces still keyed by offset only (OffDS: zeta 0x1AB8000 used at 1280x720 and 1280x180,
  0x21C0000 at 256x256), or the movie frame being only partly written because SPU decode runs at ~1 fps.
- Speed: ~1 fps is guest-bound. `[spu-smc]` hands SPURS job bodies DMA'd into local store at runtime to the SPU
  interpreter (2,097,152+ hand-offs, 64 distinct sites = table cap) in img 803694320 (entries incl. 0xA2C). The fix is to
  dump those LS code blobs, lift them as jobmods and register them by fingerprint. Not implemented yet.
- Input: only CROSS presses (0x4000) were logged by PAD_FILE; the game stayed on the title screen.
- Audio: 187.5 blocks/s real time, 0 underruns, 0 dropped, peak up to 0.21 (mostly silence at the title).

### Tests
- `python -m unittest discover -s tests -p "test_*.py"`: 206 tests OK (13 new in tests/test_runtime_rtalias.py).

## 2026-12-03 (16:20-16:31) - SAUD Profile + depth buffers keyed by size: measured results

### SAUD Profile (runtime_layer/src/saud_spu_channels.c [saud-profile], saud/profile.py)
- SAUD_PROFILE=1 writes SAUD_PROFILE_FILE (CSV) every 2 s: per (kind, image, entry) calls, own exec ns, own wait ns.
  Waits seen: channel waits (only when SPU_CH_BLOCK is on; it was off), a full raw-SPU outbound mailbox, lv2 stop
  0x110/0x111 receives. Not seen: SPURS waits serviced in the HLE (event flags, taskset WAIT_SIGNAL).
- Summary: `python -m saud profile <csv>`. Run dbON_after_20261203-162302 (118.1 s, both runs gave the same order):
  1. interp img=803694320 entry=0x07008: 6,588 calls, exec 153,860.9 ms, wait 0
  2. run img=478648341 entry=0x000F0 (Bink SPU thread): 1 call, exec 3,745.1 ms, wait 114,086.0 ms
  3. interp img=803694320 entry=0x0F4C8: 34,545 calls, exec 114,034.6 ms
  4. interp img=803694320 entry=0x08148: 33,787 calls, exec 112,351.6 ms
  5. interp img=803694320 entry=0x184C8: 16,903 calls, exec 60,659.9 ms
  First recompilation target: img 803694320 entry 0x07008 (26.4% of all SPU exec time). Entry 0x00A2C, the one with the
  most calls (430,884), used only 61.8 ms. Exec totals exceed wall time because several SPU host threads run at once.
  Caveat: with channel blocking off, a polling loop inside interpreted code is counted as exec time.

### Depth buffers keyed by (offset, size, depth format) ([saud-dbalias], SAUD_DB_ALIAS_OFF=1 = old)
- The new path is engaged (SF_SWLOG=1): OFF binds zeta 0x01AB8000 to one slot for all sizes and uses 6 slots; ON binds
  0x01AB8000 sizes to slots 1/5/6 and uses 11 slots.
- A/B on the same exe, same script (dbOFF_before_20261203-162048 vs dbON_after_20261203-162302):
  non-black share of the client area 5.66% vs 5.66% at t=60 s, 7.21% vs 7.18% at t=90 s; fps (t>=30 s, frames.csv)
  1.047 vs 1.105; backend render-frame CPU (rf_ms mean) 98.1 vs 100.4 ms; both alive and presenting at t=110 s
  (window title updated), killed by the script at 120 s; 0 HOTREAD.
- Result: no visible change. The black title background is not caused by depth surfaces shared by offset. Next
  candidates stay the movie texture (Bink on the SPU) and the interpreted SPURS job code above.

## 2026-12-03 (16:40-17:00) - T-113: WWS job modules of image 803694320 lifted and dispatched: measured results

### Capture ([saud-spudump], runtime_layer/src/saud_spu_channels.c)
- SAUD_SPU_DUMP_DIR=<dir> (+ optional SAUD_SPU_DUMP_IMG=<id>) writes the whole 256 KB local store and a sidecar the
  first time the SMC microstep hands code to the interpreter at a new (image, entry, 64-byte code hash). Off when unset.
- Capture run capture_20261203-164510 (75 s): 119 local stores of image 803694320 in NPUA80480\spu_ls_capture_20261203.
- Image 803694320 is the SPURS policy module pm_6FFFB30E41EE17BC (Wws job manager, LS 0xA00). The hot "entries" are NOT
  in it: each is inside a WWS job module that the manager streams from a fixed EBOOT address into the job code buffer
  at LS 0x4000 (DMA list, 0x4000-byte elements). All 118 non-PM capture entries map to one of 21 modules embedded in
  EBOOT.elf (header 0xC0DEC0DE at +0x20, link base 0x4000 at +0x28):
  - 0x07008: jobmod_d9a1a612ff83_e3D90, EA 0x00636300 (code 0x4030..0x7EB8). 0x7000 is `ila $r2,0x7008; bi $r2`, the
    return point of `bisl $r0,$r37` at 0x6FFC (a call through a function table at LS 0x1260); 0x7008 starts a loop that
    unpacks 16-bit fields (ila 0xFFFF masks, shlqbyi/rotmi/shli) from stack records and rebuilds quadwords with shufb.
  - 0x0F4C8: jobmod_c43468cdee63_eDF40, EA 0x0063F700. 0x08148: jobmod_415010e7fdbf_e5BB8, EA 0x00629100.
    0x184C8: jobmod_c10a9bb1dba9_e0080, EA 0x006B4F00.
  - The interpreter ran the whole job body from the first return into module code, so a profile "entry" is the
    first unlifted address of a job, and its exec time is the whole job.

### Lift + dispatch
- ps3recomp tools/lift_jobmods.py --engine-elf lifts all 21 modules with 0 unsupported instructions and registers each
  EA as a verified streamed region (spu_overlay_register_verified_region: a GET from that EA to LS 0x4000 makes the
  module resident; the first dispatch compares the code bytes once per load). No ps3recomp code was changed.
- Limitation found: lift_jobmods bounds each module's code at the highest instruction reachable by DIRECT branches.
  Code reached only through function pointers past it stays unlifted: jobmod_c10a9bb1dba9 static code_end 0x18030
  (0x184C8 and 8 other runtime entries past it), jobmod_022a5a436a94 static code_end 0x12460 (9 runtime entries past
  it). Its only seed knob (LBP_JOBMOD_EXTRA_FUNCS) is global and would seed data tails of other modules
  (jobmod_c43468cdee63 image ends at 0x12690 with data after 0x12068).
- Fix (generic): saud/spu_wws_jobmods.py reuses the ps3recomp functions unchanged and sets the seeds per module from the
  capture sidecars (module signature at LS 0x4000). code_end moved 0x18030 -> 0x1ABB4, 0x12460 -> 0x14924,
  0x103E8 -> 0x10404. Output installed in NPUA80480\project\spu (21 jobmod_* folders, jobmods_register.c,
  jobmods_manifest.json); the template CMakeLists already compiles spu/jobmods_register.c when present.
- Kill switch ([saud-spurecomp]): SAUD_SPU_RECOMP_OFF=1 makes spu_overlay_register_verified_region register nothing, so
  the same exe runs every job body in the interpreter as before.

### A/B on the same exe (sha256 518014a2...5ebd), same script (patches_20261203\live_run_spurecomp.ps1, 120 s each)
| | OFF: recompOFF_before_20261203-165446 | ON: recompON_after_20261203-165651 |
|---|---|---|
| 0x07008 interp | 6,245 calls, 151,559.1 ms exec | no interpreter hand-off (lifted) |
| 0x0F4C8 / 0x08148 / 0x184C8 interp | 116,913.2 / 111,856.0 / 58,949.9 ms | no interpreter hand-off (lifted) |
| all SPU exec (profile) | 582,577.4 ms | 283,442.2 ms |
| all interpreter exec | 576,426.0 ms (112 entries) | 85,850.1 ms (1,995 entries) |
| fps (t>=30 s, frames.csv) | 1.068 | 8.610 |
| backend rf_ms mean | 105.7 | 56.7 |
| non-black, client crop 3840x1912, t=60 s / 90 s | 3.81% / 5.31% | 9.33% / 0.47% |
| HOTREAD / GCM spin / BRANCH-TO-0 / drain-mismatch | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 |
| verified loads logged / rejected | - | 32 (log cap) / 0 |
- ON the game left the title screen: it opened 695_maintheme_medium_loop.mp3 and jbintro_gz_amb.mp3 (OFF never did),
  showed a diagonal menu band at t=60 s, then a black screen from t=90 s (title showed 31.5 fps / 8 draws at 90 s,
  5.9 fps / 2,182 draws at 100 s). The lower non-black share at 90 s is a different, later screen, not a regression of
  the same screen.
- Still interpreted ON (top): img 803694320 entry 0x0A6C8 (47.4 M calls, 60,041 ms), 0x09DA0 (12.7 M calls,
  10,971 ms), 0x35028 (1,674 ms). Why they stay interpreted (no capture of them yet: a module not seeded, or residency
  cleared by a data GET into the code span) is not diagnosed yet; next step is a capture run with the ON build. The PM "run" frame 0x009C0 is now 193,112.7 ms because lifted job time is counted
  inside it.
- frames.csv is buffered: its last row was at 99.3 s (OFF) and 113.7 s (ON) although both windows still updated their
  title at 110 s and both processes were alive at 120 s (killed by the script).

### Tests
- `python -m unittest discover -s tests -p "test_*.py"`: 240 tests OK (13 new in tests/test_runtime_spurecomp.py).

## T-114 (2026-12-03, 17:00-18:00 local time): post-title black screen, last interpreted SPU entries

### The three interpreted SPU entries (capture on the T-113 ON build, SAUD_SPU_DUMP_DIR = NPUA80480\spu_ls_capture_t114)
- 0x0A6C8: inside WWS job module jobmod_74ab0949378c_e64E0 (EBOOT EA 0x64DE00), past its static code_end 0xA608 -> a
  runtime seed missing from the lift. Fixed by re-lifting with both capture folders (code_end 0xA82C).
- 0x09DA0: inside jobmod_415010e7fdbf_e5BB8 (EA 0x629100), past static code_end 0x9CE0 -> missing seed, fixed the same
  way (code_end 0x9F04).
- 0x35028: not in any C0DEC0DE job module. A position-independent SPU code blob embedded in the EBOOT at EA
  0x672F2C-0x675490, loaded at LS ~0x32E20 while jobmod_02035ee1ec71_e9D68 is resident, entered through the thunk at
  0x350E8 (bisl $r79, r79 = base + 0x2208). lift_jobmods does not cover it; needs a PIC/overlay lift. Cost 1.5-1.9 s
  of interpreter time per 120 s run. NOT lifted.
- saud/spu_wws_jobmods.py: capture_dirs(); capture_entries() merges several capture folders; --captures is repeatable.
- Result (same script, 120 s): interpreter 74,162 ms (T-114 diagnostic run, old exe) -> 8,091-9,167 ms (new exe);
  0x0A6C8 and 0x09DA0 have 0 interpreted calls.

### Black screen: what was found and fixed (both generic, both with a kill switch)
- [saud-disptex] (SAUD_DISP_TEX_OFF=1 = old): the game samples a display buffer (0x013B0000 / 0x01734000, 1280x720,
  fmt 0xA5) as a texture right after a display draw of the same frame (fp 0x0F32E8C1 into 0x021C0000). The backend
  bound the backbuffer copy taken at the END of the PREVIOUS frame (logged: "old path: backbuffer copy of the END of
  the previous frame"). Now it binds an in-frame copy made in op order. 1 copy per frame.
- [saud-fpsnap] (SAUD_FP_SNAP_OFF=1 = old): fragment programs live in a main-memory ring; the bytes were read when the
  batch EXECUTES. 21,915 (OFF run) / 24,281 (ON run) of ~5.1-5.3 M draws had program bytes that changed between record
  and execute, i.e. ran a program that was not their own. Now compiled from a record-time copy. Pipeline misses
  after t=30 s: 255 OFF -> 42 ON.
- Neither change cures the black screen: client-area non-black at 90/100/110 s stays <= 1.5 % in both A/B arms.

### Black screen: what is still open (evidence, not proven)
- The lit scene exists on the GPU: rsxcap frame 760 0x021C0000 (before the display passes) shows the night street.
- The display buffer is used by the game as a scratch target: per shadow cascade a 168-vertex additive (ONE,ONE)
  display draw follows each lighting pass, then fp 0x0F32E8C1 copies the display into 0x021C0000. No draw in the
  recorded stream writes the final post-processed 0x021C0000 back to the display, and there is no NV3089 blit
  ([DG-NV3089] 0 lines). The screen shows only the 168-vertex passes (a horizontal band), particles and the HUD.
- Next candidates: (1) the 168-vertex display passes cover only a band -> check the vertex program (vs 37/43) output;
  (2) the final image reaches the display outside the RSX draw stream (SPU or DMA write into RSX local memory) ->
  log SPU/PPU writes into 0xC13B0000-0xC1AB8000.
- G-buffer albedo 0x01AB8000 also fades to ~0 % by frame 860 while depth stays full: a separate open item.

### Tests
- `python -m unittest discover -s tests -p "test_*.py"`: 256 tests OK (16 new in tests/test_runtime_t114.py).

