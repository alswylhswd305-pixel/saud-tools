# Tools in this repository (one line each)

Everything here is source code, scripts or documents. Licence: AGPL-3.0-or-later or a commercial licence (see `LICENSE`, `COMMERCIAL-LICENSE.md`).
Most tools are written for Windows and Python 3.10+. "Needs X" means you must bring your own legally dumped game or tool.

## SAUD Universal Recomp (`SAUD_Universal_Recomp/`)
Start with [`SAUD_Universal_Recomp/START_HERE.md`](../SAUD_Universal_Recomp/START_HERE.md).

### Converter core (`saud/`)
| File | What it does |
|---|---|
| `autoconv.py` | The AutoConverter engine: one command converts a game, builds it, play-tests it and tries known fixes. |
| `autoconv_gui.py` | The AutoConverter window: pick a game, press Convert. |
| `fixmemory.py` | Fix memory: remembers which log symptom was fixed how, and whether the fix was proven. |
| `fixlib.py` | Fix library: every fix has a detector (how to recognise the problem) and a kill switch (how to turn it off). |
| `fixdb.py` | Small SQLite knowledge base of findings, fixes and tests. |
| `link_verifier.py` | Checks the converted game's imports and links and reports GREEN / YELLOW / RED. |
| `hangdump.py` + `runtime_layer/src/saud_hangdump.c` | Diagnoses a frozen game: which thread waits for what. Read-only. |
| `hoststack.py` | Shows where every thread of a running (frozen) game is, from outside the process. |
| `profile.py` | Summarises the SPU/SPURS profile CSV written by the runtime layer. |
| `spu_jobs.py`, `spu_overlay.py`, `spu_wws_jobmods.py` | Lift SPU programs that only exist at run time (jobs, overlays, embedded job modules). |
| `audio_tool.py` | Measures and diagnoses audio delay, stutter and silent movie sound. |
| `gfxaudit.py` | Checks graphics settings against measured evidence. |
| `fast_bot.py`, `play_session.py` | Play-test bot and an interactive play session in a sandbox. |
| `formal.py` | Formal check of SPU instruction semantics (needs Z3). |
| `inputdesign.py`, `prompts.py` | Input layouts and button-prompt replacement from measured play. |
| `knowledge.py`, `features.py`, `pipeline.py`, `builder.py`, `toolchain.py`, `turbo.py`, `pkg.py`, `local_ai.py`, `function_finder.py`, `__main__.py` | Knowledge recovery, feature registry, pipeline glue, release builder, toolchain detection, parallel runner, PKG reader, offline AI helper, SPU entry finder, command line. |

### Stand-alone tools (`SAUD_Universal_Recomp/tools/`)
| File | What it does |
|---|---|
| `fps_detect.py` | Static detector: reads a decrypted game ELF and reports what paces the frame loop. Never writes. |
| `tail_catcher/saud_tail_catcher.c`, `tc_play.py` | The "Empty-Tail Catcher" hang watchdog source (one game's side build) and its play harness. |
| `rpcs3_compare/rpcs3_rsxcap.py` | Runs a sandbox RPCS3 with the play-test bot and triggers RPCS3's own RSX capture when the picture matches a reference. |
| `rpcs3_compare/rrc_decode.py`, `rrc_diff.py`, `rrc_consts.py` | Turn an RPCS3 RSX capture into a draw list, diff it against ours, and read vertex-program constants. |
| `rpcs3_compare/capd_report.py`, `clause_counts.py`, `instance_match.py` | Summarise our RSX capture folder and find objects RPCS3 draws that we do not. |
| `rpcs3_compare/frame_match.py`, `score_frames.py`, `compare_fix.py`, `map2_compare.py` | Find the frames that best match a reference picture and make before/after panels (picture compare). |
| `rpcs3_compare/ref_record.py` | Records a game window while the play-test bot presses buttons; has a `--pick` step for character-select screens. |
| `rpcs3_compare/memscan.py`, `memscan_show.py` | Read-only scan of a game process that you started yourself, for float positions; prints the hits. |
| `rpcs3_compare/gdump_compare.py` | Compares two guest-memory dumps (ours vs RPCS3). |
| `rpcs3_compare/cull_camera.py`, `cullcam_sampler.py`, `cullcam_report.py`, `gdump_*.py`, `placement_table.py`, `vfcull_*.py` | Examples for one game (offsets observed on one title): cull camera sampler, object streaming state, placement records, view-frustum cull model. |

### Diagnostics radar (`SAUD_Universal_Recomp/tools/diagnostics/`)
Original generated with ChatGPT for the repo owner; render-only fix, adapter and extra tests by Claude. See `CREDITS.md` there.
| File | What it does |
|---|---|
| `radar.py` | Compares a reference capture (for example RPCS3) with ours and writes SVG / JSON / CSV / HTML reports: geometry (drawn vs collision) and audio lanes, with colour rules and an explicit "unknown" state. Python standard library only. |
| `Start_Demo.bat`, `Start_Live_Watch.bat`, `Run_Tests.bat` | Open a demo report from the synthetic files in `demo/`, watch an `inbox/` folder for new capture pairs, run the tests. |
| `adapters/sw3z_radar_adapter.py` | Turns one raw cull snapshot of one game into radar JSON (`--exclude-larger-than` drops stage-wide bounds). |
| `adapters/radar_preview.py`, `adapters/publish_capture.py`, `adapters/INTEGRATION.md` | PNG preview, a validate-and-publish helper, and the capture file contract for new adapters. |
| `test_radar.py`, `test_render_only.py`, `test_sw3z_adapter_synthetic.py` | 27 tests on invented data. `original_v1.0/radar.py` is the unchanged first version. |

### Other folders
`docs/` design notes and lessons, `tests/` unit tests, `profiles/` per-game profiles, `system_ui/` the on-screen system menu sources, `knowledge/` recovered knowledge, `runtime_layer/` runtime sources (audio and hang dump only; the rest of the engine is not published).

## Diagnostic tools added 2026-12-05 (`tools/`)
| Folder / file | What it does |
|---|---|
| `tools/frame_pacing_doctor/doctor.py` | Frame Pacing Doctor: analyses frame-time CSVs (present vs display cadence, p95/p99, 1% low, spikes, jitter) and compares A/B trials, one variable at a time. Measures only. See `CREDITS.md` there. |
| `tools/frame_pacing_doctor/saud/sw3z_to_doctor.py` | Converts our game's frame log and window-capture log into the CSV the doctor reads. |
| `tools/frame_pacing_doctor/saud/test_doctor_nodelete.py` | The doctor's tests, rewritten to avoid temp-folder deletion, plus 2 extra checks. |
| `tools/load_trace_doctor/load_trace_doctor.py` | Load Trace Doctor: reads a run's logs and shows every file load, SPU job and stall during stage loading as a colour timeline (green progress, yellow slow, red stall or crash). Measures only. `f10_patch/` is a proposed F10 menu row. |
| `tools/geometry_radar/radar_pairs.py`, `radar_union.py` | Match cull snapshots of two runs by camera and count objects in view on the reference but not on ours. |
| `tools/geometry_radar/radar_preview.py`, `sw3z_radar_adapter.py` | Newer working versions of the radar preview and the one-game snapshot adapter (the repo-layout versions are in `SAUD_Universal_Recomp/tools/diagnostics/adapters/`). |
| `tools/hang_tools/hangcatch.ps1`, `hangcatch_sw3z.ps1` | Catch a frozen game and dump per-thread CPU and a report. |
| `tools/hang_tools/sf_hang_watchdog.ps1` | Long-running hang watchdog for the Strikeforce native build. |
| `tools/sfauto/sfauto.py` | Strikeforce explore-and-feedback loop (doubling rounds 1, 2, 4, 8), current version with side-build and screenshot-time options. |
| `tools/frame_tools/fps_pacing_run.py`, `fps_pacing_analyze.py`, `fps_pacing_chain.py` | Run and analyse frame-pacing experiments. |
| `tools/frame_tools/thread_sampler.py`, `spu_corr.py`, `spu_corr2.py` | Per-thread CPU sampler and SPU-log vs frame-segment correlation. |
| `tools/frame_tools/ref_record_play.py`, `autopilot.py`, `mk_ref_record_play.py`, `patch_run2.py`, `patch_run3.py`, `patch_run4.py` | Variants of the recorder that replay a fixed input sequence, and the small patch scripts used to produce them. |
| `tools/frame_tools/koku.py`, `mapfind.py`, `peek.py`, `recur.py`, `scene_sheet.py`, `sheet.py`, `showt.py`, `showw.py`, `showw2.py`, `tsheet.py` | Small helper scripts: contact sheets of captured frames and quick looks at logs. |

Already published elsewhere in this repo: Shadow Checker (`sfauto-tools/shadow_pass.py`, `shadow_replay.py`), Voice Checker (`sfauto-tools/voice_check.py`, `sf_voice_probe.py`), Scene Diff (`sfauto-tools/scene_diff.py`), Auto Bisect and Recomp Doctor (`sfauto-tools/recomp_doctor/`), the AutoConverter (`SAUD_Universal_Recomp/saud/`), `fps_detect.py` and `rpcs3_compare/ref_record.py` (now updated: the test bot ignores the real pad and keyboard unless `--host-input` is given).

## Other tools in the repo
| Folder | What it is |
|---|---|
| `sfauto-tools/` | Automation, diagnostics, coverage, frame-monitor and recovery tools for the Strikeforce port. |
| `ps3recomp-v020-test-launchers/` | Launcher and capture scripts from the ps3recomp v0.20 test workspace. |
| `strikeforce-recomp-repo/` | The Strikeforce-on-ps3recomp method: overrides, patches, docs, tools. |
| `nid-autolink/` | Maps the system functions a game imports to ps3recomp implementations and generates logging stubs. |
| `SAUD_WO3U_Unlimited_FPS_Fix/` | Unlimited-FPS fix for Warriors Orochi 3 Ultimate. |
| `SAUD_S10/` | Local multi-agent assistant. |
| `SAUD_Recomp_Doctor/` | Small recompilation health check. |
| `vscode-extensions/` | VS Code extensions (Aldad language, codesteps, python-arabic). |
| `aldad/` | Programs in Aldad, an Arabic-keyword programming language. |
| `VoiceLab/` | Voice generation and QA scripts (no models or audio). |
