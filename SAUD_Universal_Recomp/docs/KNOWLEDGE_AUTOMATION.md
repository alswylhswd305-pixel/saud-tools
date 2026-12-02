# Knowledge automation status (generated 2026-11-30 02:24 by `saud kb report`)

Levels: **AUTOMATED** = a tool detects/applies/replays it and checks the result; **DETECT+GUIDE** = logs are recognised automatically, the repair is guided; **TOOL-ASSISTED** = a script exists but needs a person to run or check it; **MANUAL** = knowledge only (source edits without a patch script, lessons).

Recovered: {'addresses': 17, 'builds': 124, 'env_switches': 818, 'facts': 10, 'failed': 5, 'patches': 28, 'pitfalls': 5, 'source_files': 794, 'spu_programs': 35, 'tags': 91}

Totals: AUTOMATED 62, DETECT+GUIDE 5, MANUAL 11, TOOL-ASSISTED 35

| discovery | kind | status | level | carried by |
|---|---|---|---|---|
| [sf-1814] | audio | info | AUTOMATED | extracted diff fix__sf-1814__cellAtrac.c.diff replays byte-exact |
| [sf-audiofollow] | audio | verified | AUTOMATED | extracted diff fix__sf-audiofollow__cellAudio.c.diff replays byte-exact |
| [sf-mix1801] | audio | info | AUTOMATED | extracted diff fix__sf-mix1801__cellAudio.c.diff replays byte-exact |
| Interpreter fallback sites in play logs | conversion | verified | AUTOMATED | saud pipeline scan (now also 'microstep' hand-offs) |
| SPU missed entries: Ghidra cross-check | conversion | verified | AUTOMATED | saud find-spu (sf_ghidra_spu.py) |
| SPU missed entries: resume word after stop | conversion | verified | AUTOMATED | saud find-spu --resume (reproduces the 36 fixN35/fixN27 seeds) -> relift_ghidra.py --equiv |
| [sf-1807trace] | conversion | info | AUTOMATED | extracted diff fix__sf-1807trace__ppu_fs.cpp.diff replays byte-exact |
| [sf-aimg] | conversion | info | AUTOMATED | shared-runtime patch upstream__runtime__spu__spu_channels.c.diff replays on clean upstream |
| [sf-ipc] | conversion | info | AUTOMATED | shared-runtime patch upstream__runtime__spu__spu_interp.c.diff replays on clean upstream (with 1 other tags) |
| [sf-isc] | conversion | info | AUTOMATED | shared-runtime patch upstream__runtime__spu__spu_interp.c.diff replays on clean upstream (with 1 other tags) |
| [sf-mtcprobe] | conversion | info | AUTOMATED | patch fixN12_mtcprobe:mtcprobe replays byte-exact |
| [sf-port] | conversion | info | AUTOMATED | shared-runtime patch upstream__runtime__ppu__ppu_loader.cpp.diff replays on clean upstream |
| [sf-r3] | conversion | info | AUTOMATED | shared-runtime patch upstream__runtime__spu__spu_lifted_job.h.diff replays on clean upstream |
| [sf-smclog] | conversion | candidate | AUTOMATED | patch fixN19_spuentry:smclog replays byte-exact; detected by spu-interp-new-site |
| [sf-spu] | conversion | info | AUTOMATED | shared-runtime patch upstream__runtime__spu__spu_workload.c.diff replays on clean upstream |
| [sf-spuneg] | conversion | verified | AUTOMATED | extracted diff fix__sf-spuneg__spu_channels.c.diff replays byte-exact |
| Disk full | diagnosis | verified | AUTOMATED | signature disk-full -> command |
| Game image (EBOOT.elf) not found | diagnosis | info | AUTOMATED | signature elf-missing -> command |
| Game image is not a decrypted 64-bit ELF | diagnosis | info | AUTOMATED | signature elf-not-decrypted -> command |
| SPU code handed to the interpreter after micro-stepping (missed entry inside a program) | diagnosis | verified | AUTOMATED | signature spu-interp-microstep -> spu-relift |
| [sf-1803] | graphics | info | AUTOMATED | extracted diff fix__sf-1803__rsx_commands.c.diff replays byte-exact |
| [sf-1805] | graphics | info | AUTOMATED | extracted diff fix__sf-1805__rsx_commands.c.diff replays byte-exact |
| [sf-1806] | graphics | info | AUTOMATED | extracted diff fix__sf-1806__rsx_commands.c.diff replays byte-exact |
| [sf-1810scoped] | graphics | candidate | AUTOMATED | extracted diff fix__sf-1810scoped__rsx_d3d12_backend.c.diff replays byte-exact |
| [sf-aniso] | graphics | info | AUTOMATED | patch fixN26_aniso:aniso replays byte-exact |
| [sf-attrmask1803] | graphics | info | AUTOMATED | patch fixN10_vmask:vmask replays byte-exact |
| [sf-esc] | graphics | candidate | AUTOMATED | extracted diff fix__sf-esc__rsx_d3d12_backend.c.diff replays byte-exact |
| [sf-flipcatch] | graphics | info | AUTOMATED | patch fixN13_flipcatch:flipcatch replays byte-exact |
| [sf-fpbuf] | graphics | verified | AUTOMATED | patch fixN23_fpbuf:fpbuf replays byte-exact |
| [sf-hidpi] | graphics | info | AUTOMATED | patch fixN22_rscale:rscale replays byte-exact |
| [sf-iqsum] | graphics | info | AUTOMATED | patch fixN20_d3ddbg:iqsummary replays byte-exact |
| [sf-poly1800] | graphics | info | AUTOMATED | extracted diff fix__sf-poly1800__rsx_commands.c.diff replays byte-exact |
| [sf-ring1802] | graphics | info | AUTOMATED | patch fixN15_gputime:gputime replays byte-exact |
| [sf-rscale] | graphics | verified | AUTOMATED | patch fixN22_rscale:rscale replays byte-exact |
| [sf-scissor1803] | graphics | info | AUTOMATED | patch fixN22_rscale:rscale replays byte-exact |
| [sf-srgb1798] | graphics | info | AUTOMATED | extracted diff fix__sf-srgb1798__rsx_commands.c.diff replays byte-exact |
| [sf-texcc1803] | graphics | info | AUTOMATED | patch fixN22_rscale:rscale replays byte-exact |
| [sf-vbdiag] | graphics | info | AUTOMATED | patch fixN11_vbdiag:vbdiag replays byte-exact |
| [sf-vfetch] | graphics | verified | AUTOMATED | patch fixN5_draw:wcfix replays byte-exact |
| [sf-vmask] | graphics | info | AUTOMATED | patch fixN10_vmask:vmask replays byte-exact |
| [sf-winorigin1803] | graphics | info | AUTOMATED | patch fixN22_rscale:rscale replays byte-exact |
| [sf-bind] | input | candidate | AUTOMATED | patch fixN34_bindings:bindings replays byte-exact |
| [sf-inswitch] | input | info | AUTOMATED | patch fixN29_inputswitch:inputswitch replays byte-exact |
| [sf-kbm] | input | info | AUTOMATED | patch fixN24_kbm:kbm replays byte-exact |
| [sf-n3b] | input | verified | AUTOMATED | extracted diff fix__sf-n3b__cellPad.c.diff replays byte-exact |
| [sf-osk] | input | info | AUTOMATED | patch fixN30_osk:osk_host replays byte-exact |
| [sf-sdl3] | input | verified | AUTOMATED | patch fixN21_sdl3pad:sdl3pad replays byte-exact |
| [sf-texrep] | input | info | AUTOMATED | patch fixN28_texrep:texrep replays byte-exact |
| [sf-cbrange] | performance | info | AUTOMATED | patch fixN9_cb:cbrange replays byte-exact |
| [sf-gputime] | performance | candidate | AUTOMATED | patch fixN15_gputime:gputime replays byte-exact |
| [sf-maxdraws] | performance | candidate | AUTOMATED | patch fixN16_maxdraws:maxdraws replays byte-exact |
| [sf-psolib] | performance | info | AUTOMATED | extracted diff fix__sf-psolib__rsx_d3d12_backend.c.diff replays byte-exact |
| [sf-srvdedup] | performance | verified | AUTOMATED | extracted diff fix__sf-srvdedup__rsx_d3d12_backend.c.diff replays byte-exact |
| [sf-stripix] | performance | verified | AUTOMATED | extracted diff fix__sf-stripix__rsx_d3d12_backend.c.diff replays byte-exact |
| [sf-vslin] | performance | info | AUTOMATED | extracted diff fix__sf-vslin__rsx_d3d12_backend.c.diff replays byte-exact |
| [sf-wcfix] | performance | verified | AUTOMATED | patch fixN5_draw:wcfix replays byte-exact |
| Atomic save writes | system_library | verified | AUTOMATED | fixN32 patch + test_atomicsave.c (11 checks) |
| [sf-atomicsave] | system_library | info | AUTOMATED | patch fixN32_atomicsave:atomicsave replays byte-exact; detected by save-replace-failed |
| Build gate (harness noise = INCONCLUSIVE, crowd median) | test_result | verified | AUTOMATED | saud pipeline gate |
| Release candidate from one manifest | tool | verified | AUTOMATED | saud build + saud kb reproduce |
| Toolchain / environment drift | tool | verified | AUTOMATED | saud tools snapshot/verify/plan |
| Button prompt art from the game's own textures | ui | verified | AUTOMATED | saud prompts build/keys |
| ATRAC all-on-memory clips rejected (silent character voices) | diagnosis | verified | DETECT+GUIDE | signature voice-onmem-rejected -> env |
| Game reads a PS3 firmware file (dev_flash) | diagnosis | verified | DETECT+GUIDE | signature firmware-file-read -> manual |
| Indirect branch to address 0 | diagnosis | info | DETECT+GUIDE | signature branch-to-zero -> manual |
| Replay desync (harness) | diagnosis | info | DETECT+GUIDE | signature harness-desync -> manual |
| Test robot did not reach the scene (harness, not the build) | diagnosis | info | DETECT+GUIDE | signature harness-route -> manual |
| [sf-atrac] | audio | info | TOOL-ASSISTED | extracted diff fix__sf-atrac__cellAtrac.c.diff replays, but bundles 1 other tag(s): split by hand to reuse alone |
| [sf-mixpace1805] | audio | info | TOOL-ASSISTED | extracted diff fix__sf-mixpace1805__cellAudio.c.diff replays, but bundles 3 other tag(s): split by hand to reuse alone |
| [sf-mixwatch] | audio | info | TOOL-ASSISTED | extracted diff fix__sf-mixwatch__cellAudio.c.diff replays, but bundles 3 other tag(s): split by hand to reuse alone |
| [sf-threadwatch] | audio | info | TOOL-ASSISTED | extracted diff fix__sf-threadwatch__cellAudio.c.diff replays, but bundles 3 other tag(s): split by hand to reuse alone |
| [sf-timer1805] | audio | info | TOOL-ASSISTED | extracted diff fix__sf-timer1805__cellAudio.c.diff replays, but bundles 3 other tag(s): split by hand to reuse alone |
| [sf-vzero] | audio | info | TOOL-ASSISTED | extracted diff fix__sf-vzero__cellAtrac.c.diff replays, but bundles 3 other tag(s): split by hand to reuse alone |
| [sf-1808voice] | conversion | info | TOOL-ASSISTED | extracted diff fix__sf-1808voice__cellAtrac.c.diff replays, but bundles 3 other tag(s): split by hand to reuse alone |
| [sf-blackhang] | conversion | info | TOOL-ASSISTED | extracted diff fix__sf-blackhang__cellAtrac.c.diff replays, but bundles 1 other tag(s): split by hand to reuse alone |
| [sf-fix] | conversion | info | TOOL-ASSISTED | extracted diff fix__sf-fix__spu_workload.c.diff replays, but bundles 3 other tag(s): split by hand to reuse alone |
| [sf-lc] | conversion | info | TOOL-ASSISTED | extracted diff fix__sf-lc__cellSpurs.c.diff replays, but bundles 2 other tag(s): split by hand to reuse alone |
| [sf-mtc] | conversion | info | TOOL-ASSISTED | patch script fixN7_mtc:mtc (NO-INPUT) |
| [sf-n1] | conversion | info | TOOL-ASSISTED | extracted diff fix__sf-n1__spu_channels.c.diff replays, but bundles 2 other tag(s): split by hand to reuse alone |
| [sf-n2] | conversion | verified | TOOL-ASSISTED | extracted diff fix__sf-n2__spu_channels.c.diff replays, but bundles 2 other tag(s): split by hand to reuse alone |
| [sf-n3] | conversion | verified | TOOL-ASSISTED | extracted diff fix__sf-n3__spu_channels.c.diff replays, but bundles 2 other tag(s): split by hand to reuse alone |
| [sf-n4] | conversion | info | TOOL-ASSISTED | patch script fixN4_spuimg:main_n4 (NO-INPUT) |
| [sf-spursfix] | conversion | info | TOOL-ASSISTED | extracted diff fix__sf-spursfix__cellSpurs.c.diff replays, but bundles 2 other tag(s): split by hand to reuse alone |
| [sf-fstrace-fail] | fix | info | TOOL-ASSISTED | extracted diff fix__sf-fstrace-fail__ppu_hle.cpp.diff replays, but bundles 3 other tag(s): split by hand to reuse alone |
| [sf-fstrace] | fix | info | TOOL-ASSISTED | extracted diff fix__sf-fstrace__ppu_hle.cpp.diff replays, but bundles 3 other tag(s): split by hand to reuse alone |
| [sf-stubhit] | fix | info | TOOL-ASSISTED | extracted diff fix__sf-stubhit__ppu_hle.cpp.diff replays, but bundles 3 other tag(s): split by hand to reuse alone |
| [sf-1804] | graphics | info | TOOL-ASSISTED | extracted diff fix__sf-1804__rsx_d3d12_backend.c.diff replays, but bundles 2 other tag(s): split by hand to reuse alone |
| [sf-1806b] | graphics | info | TOOL-ASSISTED | extracted diff fix__sf-1806b__rsx_d3d12_backend.c.diff replays, but bundles 1 other tag(s): split by hand to reuse alone |
| [sf-cliprange1803] | graphics | info | TOOL-ASSISTED | extracted diff fix__sf-cliprange1803__rsx_d3d12_backend.c.diff replays, but bundles 7 other tag(s): split by hand to reuse alone |
| [sf-diag1796] | graphics | info | TOOL-ASSISTED | extracted diff fix__sf-diag1796__cellGcmSys.c.diff replays, but bundles 1 other tag(s): split by hand to reuse alone |
| [sf-fix1795] | graphics | info | TOOL-ASSISTED | extracted diff fix__sf-fix1795__rsx_d3d12_backend.c.diff replays, but bundles 2 other tag(s): split by hand to reuse alone |
| [sf-fix1797] | graphics | info | TOOL-ASSISTED | extracted diff fix__sf-fix1797__cellGcmSys.c.diff replays, but bundles 1 other tag(s): split by hand to reuse alone |
| [sf-frame] | graphics | info | TOOL-ASSISTED | extracted diff fix__sf-frame__rsx_d3d12_backend.c.diff replays, but bundles 2 other tag(s): split by hand to reuse alone |
| [sf-gamma1801] | graphics | info | TOOL-ASSISTED | extracted diff fix__sf-gamma1801__rsx_d3d12_backend.c.diff replays, but bundles 8 other tag(s): split by hand to reuse alone |
| [sf-memo] | graphics | info | TOOL-ASSISTED | extracted diff fix__sf-memo__rsx_d3d12_backend.c.diff replays, but bundles 2 other tag(s): split by hand to reuse alone |
| [sf-shlog1801] | graphics | info | TOOL-ASSISTED | extracted diff fix__sf-shlog1801__rsx_d3d12_backend.c.diff replays, but bundles 8 other tag(s): split by hand to reuse alone |
| [sf-vpxform1803] | graphics | info | TOOL-ASSISTED | extracted diff fix__sf-vpxform1803__rsx_d3d12_backend.c.diff replays, but bundles 7 other tag(s): split by hand to reuse alone |
| [sf-vtxinv1803] | graphics | info | TOOL-ASSISTED | extracted diff fix__sf-vtxinv1803__rsx_d3d12_backend.c.diff replays, but bundles 7 other tag(s): split by hand to reuse alone |
| [sf-mtvtx] | performance | info | TOOL-ASSISTED | extracted diff fix__sf-mtvtx__rsx_d3d12_backend.c.diff replays, but bundles 2 other tag(s): split by hand to reuse alone |
| [sf-pace1801] | performance | info | TOOL-ASSISTED | extracted diff fix__sf-pace1801__rsx_d3d12_backend.c.diff replays, but bundles 2 other tag(s): split by hand to reuse alone |
| [sf-sc1812] | performance | info | TOOL-ASSISTED | extracted diff fix__sf-sc1812__rsx_d3d12_backend.c.diff replays, but bundles 5 other tag(s): split by hand to reuse alone |
| [sf-sw1813] | performance | info | TOOL-ASSISTED | extracted diff fix__sf-sw1813__rsx_d3d12_backend.c.diff replays, but bundles 5 other tag(s): split by hand to reuse alone |
| [sf-gatefix] | conversion | info | MANUAL | source edit only (no patch script): fix1795, fix1797 |
| Fetching psdevwiki: bot check; archive.org fetch refused by policy. | failed_experiment | info | MANUAL | Fix DB lesson (do not repeat) |
| Guard-page tracer from boot (trace_t1: edge pages shared with hot data; trace_t2: still stalls with 0 hits). A | failed_experiment | info | MANUAL | Fix DB lesson (do not repeat) |
| Multithreaded vertex conversion (native_n6, [sf-mtvtx]): only -7 % per draw in the village; conversion is no l | failed_experiment | info | MANUAL | Fix DB lesson (do not repeat) |
| RPCS3 to import encrypted retail saves: not supported by this RPCS3 build. | failed_experiment | info | MANUAL | Fix DB lesson (do not repeat) |
| Walking replays: early failures were TOOL bugs, now fixed (wrong clock; 2-poll holds lost the stick every othe | failed_experiment | info | MANUAL | Fix DB lesson (do not repeat) |
| [sf-crash] | fix | info | MANUAL | source edit only (no patch script): fix1795, fix1797 |
| [sf-n2b] | fix | info | MANUAL | source edit only (no patch script): fixN1_native |
| [sf-watch] | fix | info | MANUAL | source edit only (no patch script): fixT1_watch |
| [sf-ft1810] | graphics | info | MANUAL | source edit only (no patch script): fix1811_combined, fix1814_audiotiming |
| [sf-ft] | performance | info | MANUAL | source edit only (no patch script): fix1811_combined, fix1814_audiotiming |
