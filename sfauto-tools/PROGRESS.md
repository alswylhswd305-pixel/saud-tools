# PROGRESS (generated 2026-11-28 19:47 by sfauto/tools/progress.py)

Test copy only. Numbers are measured by tools, not estimated. Rule: no claim without a measurement or a file.

## Index

| measure | value | how it is counted |
|---|---|---|
| Game functions recompiled | **6444 / 6444 = 100.0%** | functions in out/EBOOT.functions.json that have a definition in port/recompiled (23659 definitions in total, 33 files; the extra ones are additional entry points) |
| System functions implemented | **269 / 346 = 77.7%** | auto-classified NIDs (published baseline: 267) |
| RSX methods the game uses that are handled | **214 / 228 = 93.9%** | methods the game wrote at least once (all 798 known methods: 414 handled = 51.9%) |
| Tracked issues closed | **7 / 12 = 58.3%** | progress_items.json |
| **Status index** | **82.5%** | plain average of the four ratios above; NOT a schedule |

- Game functions: 6444 / 6444 have a recompiled definition (your note said 6444/6444: matches).
Differences from the numbers in your status note (VERIFIED by the tools; the published baselines used older sources/rules):

- System functions: tool says 269 implemented of 346 (note says 268/346 = 77%).
- RSX: tool says 414 of 798 methods handled overall = 51.9% (note says ~80%; the 'used by the game' ratio above is the closer measure).

## System functions still fake or missing (used by the game, sorted by calls)

| NID | module | status | calls |
|---|---|---|---:|

Other stubs never called in the logs: 36 (status counts: {'missing': 36, 'stub': 36, 'implemented': 269, 'uncertain': 4, 'partial': 1}).

## Unresolved NIDs seen at runtime

- last run: 1  | union of the last 10 runs: 6

- 0x0D0C2F0C cellSailDescriptorSetEs
- 0x7EB8D6B5 cellSailSoundAdapterGetFrame
- 0xA8AFA7D4 sceNpBasicGetCustomInvitationEntryCount
- 0xC044FAB1 cellSailDescriptorOpen
- 0xEEC22809 cellSailSoundAdapterUpdateAvSync
- 0xF25F197D cellSailSoundAdapterGetFormat

## RSX methods used but not handled (top)

| method | name | class | writes | draws affected |
|---|---|---|---:|---:|
| 0x1EF8 | NV4097_SET_TRANSFORM_TIMEOUT | unhandled | 30231 | 0 |
| 0x0A2C | NV4097_SET_VIEWPORT_OFFSET.w | stored-but-unused | 26724 | 0 |
| 0x0A3C | NV4097_SET_VIEWPORT_SCALE.w | stored-but-unused | 26724 | 0 |
| 0x020C | NV4097_SET_SURFACE_PITCH_A | stored-but-unused | 11669 | 850 |
| 0x022C | NV4097_SET_SURFACE_PITCH_Z | stored-but-unused | 11669 | 834 |
| 0x021C | NV4097_SET_SURFACE_PITCH_B | stored-but-unused | 11669 | 0 |
| 0x0280 | NV4097_SET_SURFACE_PITCH_C | stored-but-unused | 11669 | 0 |
| 0x0284 | NV4097_SET_SURFACE_PITCH_D | stored-but-unused | 11669 | 0 |
| 0x0100 | NV4097_NO_OPERATION | unhandled | 11669 | 0 |
| 0x0A68 | NV4097_SET_POLY_OFFSET_FILL_ENABLE | unhandled | 2120 | 834 |
| 0x0A78 | NV4097_SET_POLYGON_OFFSET_SCALE_FACTOR | unhandled | 2120 | 834 |
| 0x0A7C | NV4097_SET_POLYGON_OFFSET_BIAS | unhandled | 2120 | 834 |
| 0x1828 | NV4097_SET_FRONT_POLYGON_MODE | unhandled | 1 | 0 |
| 0x182C | NV4097_SET_BACK_POLYGON_MODE | unhandled | 1 | 0 |

## Issues

| id | title | status | verified | next step |
|---|---|---|---|---|
| shadows-static | Village well and building geometry clips out of the captured shadow map | investigating | 2026-11-28 | Decide the hardware default for a never-written disabled attribute from behaviour evidence (RPCS3 capture/behaviour, not code), e.g. whether libgcm's default state writes attribute current values. Only then make a switchable fix in a NEW build (e.g. default current value of attr1.x), verify the well casts a shadow. |
| poly-offset | Polygon offset in the shadow pass: applied (not the cause) | done | 2026-11-28 | None unless an RPCS3 capture shows different bias values. |
| voice | Character voices: fix verified on the shipped 1806voice exe (decode log + heard) | done | 2026-11-28 | None. The source default is still OFF; only the launcher enables SF_ATRAC_ONMEM_OK=1. |
| lwcond-real | lwcond: real waits for every cond (SF_LWCOND=2 default) | proposed | 2026-11-28 | User approval to apply and rebuild. |
| stage3 | Stage 3 state | unknown | - | Ask the user how a quest is started from the village (which NPC/button), then run it through sf_session.py and screenshot at 30 s, 2 min. |
| lighting | Lighting differences vs RPCS3 | open | - | imgdiff against same-camera RPCS3 frames. |
| pacing | Frame pacing | open | - | Log frame times over a 60 s village run. |
| non-real-fn | cellSail and sceNp functions the game calls: audit | done | 2026-11-28 | None for cellSail/sceNp. Next real-gameplay items: Voice.bin trigger, static shadows. |
| coverage-false-positive | Static coverage scan under-counts tagged handlers | done | 2026-11-28 | Keep stubhit_table.tsv from each run; add a check for handlers that return 0 without writing outputs. |
| doctor-integration | SAUD Recomp Doctor + Auto Bisect integrated and validated | done | 2026-11-28 | Run sf_regress.py --run once after every build; 35 older logs stay UNKNOWN (no frame counter). |
| freeze-1792-rootcause | 1792 freeze: SPURS tasks never retire | done | 2026-11-28 | None; the scanner raises it automatically if it comes back. |
| saud-recovery-integration | SAUD audio + RSX recovery tools integrated and validated | done | 2026-11-28 | Re-run after each build with the fixed log switches. |

### Evidence

- **shadows-static**: Native frame 9676, depth target 29283, 697 draws. Exact object-space triangles from the color pass recur in the shadow pass: well roof 33/33, post 96/96, base 11/11, pail 72/72, left house wall 109/109, left roof 86/86, gate roof 7/7 and right building 84/84. Byte comparison of the 24-bit depth plane immediately before and after each draw: 325/697 events changed depth in frame 9676 and 310/1008 in frame 9550. Every named well/building draw left depth identical in both frames, while the player changed it in both. All eight sampled shadow draws in frame 9676 produce zero potentially visible nondegenerate triangles. The player control retains 139. The well roof vertex shader (resource 29447) selects the second matrix, c263..265. Its first vertex lands outside the shadow clip volume at NDC (-1.357, 1.326, 0.684). The rigid c260..262 rows equal the color draw's model matrix and put the same vertex inside at (0.234, 0.061, 0.640). For all eight draws the second matrix predicts the captured output of all 3,504 submitted vertices to within 0.0035 per clip component. Each first matrix is bit-identical to that draw's color-pass model, and using it in the offline calculation puts 3,456 vertices inside. Earlier frame 9549 shader groups, 99.6% draw submission, normal DXT5 diffuse and the measured shadow bias do not identify a submitted object's geometry or clip coordinates. Evidence: sfauto/tools/out/well_9676_codex/HANDOFF.md. | 2026-11-28 19:30 logged session (play_logs/attr1trace_20261128-193003_stderr.log, FACES_CTL list+deep, listed frame 19561): shadow pass = z 0x003A0000, draws #0-568. VS hash D54F73A6 (branch bits 0x4, path pc 9->40->41) serves both skinned draws (am=0x0183: attr1 weight + attr7 bone ids, c467=1) and 241 rigid draws (am=0x0101: attr1 and attr7 DISABLED, c467 absent/0 -> bone ids fall back to c466=(0,3,6,9)). Draw #58 (240 verts, rigid): attr1 format=0x5 (size 0). The game never writes any vertex current-value method (0x1880/0x1900/0x1940/0x1980/0x1C00/0x1E40 absent from rsx_census), so the port feeds the reset value (0,0,0,1) (rsx_vertex_fetch.c:36, rsx_commands.c:75) -> v1.x=0 -> full weight on c263..265, which for #58 is not a valid rotation (stale palette data) while c260..262 is the model matrix. Verified: that is exactly the path Codex measured. UNKNOWN: what the real RSX supplies for a disabled attribute that was never written (the game evidently needs v1.x=1). Files: play_cwd/faces_vp_D54F73A6_b4.hlsl, faces_c_f20351_d58.txt, faces_c_f22811_d241.txt, play_logs/list19561.txt.
- **poly-offset**: Captures frame9676/12230/9550/9555: the shadow-pass pipeline states carry DepthBias=29360 and SlopeScaledDepthBias=1.0 (rdc_passes.py pso_state). The static-scan "unhandled" flag on NV4097_SET_POLY_OFFSET_FILL_ENABLE does not mean the bias is missing. Whether the VALUES equal the game's intent is not compared (no RPCS3 reference).
- **voice**: FIXED and confirmed by a hand-played test with SF_ATRAC_ONMEM_OK=1 (play_logs/voicetrace_20261128-160920_stderr.log, read while the game was still running): user heard voices; voice_check.py: 11 voice clips decoded, 614 decode calls, 0 all-zero blocks, 0 decode failures, none deleted undecoded, peak 1.034, GetStreamDataInfo on the voice handle rc=0 x1404 (was 0x80610341 for 15 of 15 clips). Cause: cellAtracGetStreamDataInfo returned ALLDATA_IS_ONMEMORY for every all-on-memory voice clip (sfauto/fix1797/src/cellAtrac.c:506-508), so the game deleted the decoder without decoding. Fix = return OK with zero writable bytes (earlier atrac_work/cellAtrac_voices.patch idea, never in the live copy). Shipped as exe_copies/1806voice (the 1806 link with only cellAtrac.obj swapped) and the normal launcher PLAY_Strikeforce_1806voice.bat (SF_ATRAC_ONMEM_OK=1 by default; =0 restores the old behaviour). Backups: sfauto/backups/1806_20261128-161409 (exe), PLAY_Strikeforce_1806.bat.bak_*, VOICETRACE.bat.bak_*. The default in the source/exe itself is still OFF; only the launcher turns it on. | 2026-11-28 17:50 SAUD audio tool: trace compare known-good (160920, fix on, voices heard) vs known-bad (153315, silent): 6 clip instances observed in both, first divergence = decode for all 6 (request ok, open ok, decode ok vs error rc 0x80610341); good-vs-good control = no divergence. 1806voice user session (163206): fix branch armed (line 31467) and 16 voice clips requested, but no decode-level log (SF_ATRAC_LOG / SF_VOICE_ZLOG were off): decode and audibility on the 1806voice exe are UNVERIFIED. submit/mix/output are not observable from our logs. Offline recheck of the four saved 1806voice sessions: one has 16 mono requests with no decode summaries and the other three have no recorded mono request. Most recent session (172733) is UNKNOWN. | 2026-11-28 19:30 attr1trace session on the SHIPPED 1806voice exe (MD5 90E7F311...), SF_ATRAC_LOG=1 SF_VOICE_ZLOG=1: voice_check.py = 13 clips requested, 776 decode calls, 0 all-zero blocks, 0 failures, none deleted undecoded, peak 1.079 -> decode CONFIRMED on 1806voice. Offline: vgmstream-cli and at3tool decodes of the six original clips agree to 1 LSB (sfauto/tools/out/vgm_compare_20261128). Operator confirmed voices were heard in that session (2026-11-28).
- **lwcond-real**: Test runs (130 s and a full title->village run) clean: no stall, poll_wait=0, signal_all 1928/s -> 0/s. Patch lwcond_default2_PROPOSED.patch is NOT applied.
- **stage3**: 2026-11-28 16:45-17:10: interactive session (sf_session.py) booted the save to Lou Sang Village (Shu Chapter 1). Start menu: Equipment, ?, City Upgrade, ?, Map, System... Map shows Lou Sang Village, Guang Zong, Luo Yang, Wan. View Quests (Triangle) lists ONE battle quest: Yellow Turban Menace (1 star, battlefield Wan Castle, enemy Yellow Turbans, commander Zhang Liang, 30 min). I did not find the control that starts it: CROSS jumps/attacks, CIRCLE and TRIANGLE did nothing next to the NPCs and the gate guard. No stage 3 screenshot yet. Earlier notes (sfauto/stage3_freeze/NOTES.md, progress/stage_progress.md) say stage 3 showed a black 3D scene on the user's TV with HUD and audio alive, while in-window PrintWindow captures showed the scene.
- **lighting**: No measurement yet.
- **pacing**: No measurement yet.
- **non-real-fn**: Backup first: sfauto/backups/1807trace_20261128-144231 (exe) and src_audit_20261128-144231 (sources). audit_handlers.py flagged 28 of the 157 imports the last run called; read each flagged handler that matters for gameplay: sceNpBasicGetCustomInvitationEntryCount validates the pointer and writes count=0 (strikeforce_sys1804.inc); cellSail Set*Adapter store the adapter pointer (strikeforce_movie.inc:730); GetFrame/GetFormat/UpdateAvSync have real logic and gating; cellSpursCreateTaskset and cellAtracCreateDecoderExt delegate to real implementations; heap functions return real pointers; cellGcmGetControlRegister returns the fixed control-register address. No defect found, no code changed. Not read in detail: cellKb* (keyboard, not needed for gameplay), _cellGcmSetFlipCommand (rendering works), _cellSpursAttributeInitialize.
- **coverage-false-positive**: sf_coverage.py now overrides the static classification with the runtime handler table: implemented 228 -> 269 of 346.
- **doctor-integration**: sfauto/tools/recomp_doctor: 30 unit tests + 10 end-to-end bisect checks pass; scanner flags exactly one of 80 logs (the documented 1792 SPURS freeze) and 44 healthy runs pass; negative controls fail correctly (1792 freeze, silent-voice session). Stable exes untouched (1806 md5 equals its backup). See README_SF_DOCTOR.md.
- **freeze-1792-rootcause**: Log stubs1792pad_20261127-214756: 258 tasks created, 0 task_exit (healthy runs ~2 creates per exit line, e.g. 34590 create / 17287 exit); the 128-slot pool fills at line 9003 and "no free task id" repeats 2107 times. Not reproduced by any later build (44 healthy runs incl. SF_LWCOND=2), so it does not come from all-real lwcond alone.
- **saud-recovery-integration**: sfauto/tools/saud_recovery: tools unchanged in audio/ rsx/ (24 own tests pass) + 19 adapter tests; real logs/captures converted; see README_SAUD_RECOVERY.md.

## Offline checks

- `python -I -B sfauto/tools/shadow_pass.py 9676` lists meshes and marks which draw events changed the saved frame's depth map.
- `python -I -B sfauto/tools/voice_check.py` checks the newest play log. Add a stderr log path to select a session.
- `python -I -B sfauto/tools/scene_diff.py BEFORE.png AFTER.png` compares same-camera screenshots at equal resolution and saves the difference.

Next refresh: `python sfauto/tools/progress.py` (add `--fast` to skip the 100 MB logs; ~2 min otherwise).
