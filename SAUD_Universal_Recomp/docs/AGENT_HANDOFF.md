# Agent handoff: Dynasty Warriors: Strikeforce (BLUS30471) — generated 2026-12-02 17:31 by `saud kb handoff`

Everything here is regenerated from the project's own files; rerun `python -m saud kb harvest && python -m saud kb handoff` after any change. Do not rely on chat history.

## Rules (owner)
- Never modify original game files, personal saves or stable builds (stable = native_n22). Automated tests use sandbox save copies (PS3_GAMEDATA_ROOT).
- One game instance at a time; never close a process you did not start; no GPU tests while the owner plays.
- Only commercially usable licences (MIT/BSD/Apache/Zlib preferred); LGPL only as the separate at3.dll; no GPL/AGPL in the product.
- Ask before installing software, admin rights, purchases, licensing decisions. Never publish to GitHub.
- Never fake results; harness errors are INCONCLUSIVE, not PASS or FAIL. Do not claim 100% without measured evidence.
- Extend existing tools (saud package) instead of adding standalone scripts.

## Start here
```
cd SAUD_Universal_Recomp
python -m saud kb selfcheck          # engine integrity
python -m saud pipeline report       # release checklist -> docs/COMPLETION_STATUS.md
python -m saud kb diagnose ..\play_logs --newest 5
python -m saud build profiles/strikeforce/rc.json --out rcN
python -m saud kb reproduce sfauto/exe_copies/rc1
python -m saud tools verify
```

## Knowledge recovered
{"addresses": 17, "builds": 150, "env_switches": 830, "facts": 10, "failed": 5, "patches": 51, "pitfalls": 5, "source_files": 806, "spu_programs": 35, "tags": 109}

Fix DB: {"audio/info": 8, "audio/verified": 2, "bug/candidate": 1, "bug/verified": 4, "compatibility/info": 1, "compatibility/verified": 4, "conversion/candidate": 13, "conversion/info": 17, "conversion/verified": 4, "fact/verified": 10, "failed_experiment/info": 6, "fix/info": 13, "graphics/candidate": 2, "graphics/info": 38, "graphics/verified": 7, "input/candidate": 1, "input/info": 7, "input/verified": 2, "performance/candidate": 2, "performance/info": 9, "performance/verified": 5, "platform/info": 1, "system_library/info": 1, "test_result/verified": 3, "tool/info": 6, "tool/verified": 1}

Files: `SAUD_Universal_Recomp/knowledge/strikeforce/` tags.json (every [sf-*] code fix: where, env switches, status), env.json (every getenv switch + launcher defaults + docs), patches.json + patch_check.json (replayable fixes), builds.json, addresses.json (guest address map), spu.json, lessons.json (facts, failed approaches, pitfalls), doc_index.json.

## Builds
| build | md5 | launcher | journal status |
|---|---|---|---|
| golden_g7 | 123207BFB28C8E3F06BAE3D1741B1B7B | PLAY_Strikeforce_GOLDEN_G7.bat | VERIFIED in real play |
| native_n2 | FECF20F5667700B13B0D2092F441A0D2 | PLAY_Strikeforce_NATIVE_N2.bat | REJECTED: stalls after title with both modules on |
| native_n20 | 2C1C04738B9C2C1A1BE7B71C4BCEDC40 | PLAY_Strikeforce_NATIVE_N20.bat | verified: SDL3 init + Xbox Series X pad detected |
| native_n21 | D1480508F93D64205B1B522D39196B8D | PLAY_Strikeforce_NATIVE_N21.bat | verified: x3 crowd 59.8 fps p95 19.1 |
| native_n22 | 524B51359594BB79415D9292DF5BB9BD | PLAY_Strikeforce_NATIVE_N22.bat, PLAY_Strikeforce_RELEASE_N22.bat | **DEFINITIVE CANDIDATE (automated 17:49-18:00, STABILIZATION s.45)**: first-battle shader hitch gone (session 3: 0 shade |
| native_n23 | 5F4E560242943147A7203E995861D96D | PLAY_Strikeforce_NATIVE_N23.bat | built; regression folded into n24 |
| native_n24 | 959CFB0180833350C7F7EBEF324863D6 | PLAY_Strikeforce_NATIVE_N24.bat | CANDIDATE: offline equivalence 18,804 instructions x 24 trials 0 mismatches; game regression queued |
| native_n25 | B3E490A559461525EB58C5476C0718DF | PLAY_Strikeforce_NATIVE_N25.bat |  |
| native_n26 | EE2E926FE9570D1D60D4AF009B3ACA9E | PLAY_Strikeforce_NATIVE_N26.bat |  |
| native_n27 | 2E014E17AD3B5069DDFCC0E68673F200 | PLAY_Strikeforce_NATIVE_N27.bat |  |
| native_n28 | DA654CCCDB27E4FC24BE2E314AFDB71A | PLAY_Strikeforce_NATIVE_N28.bat |  |
| native_n29 | FE39EAFFEB460221FC256FA6E4B4A15A | PLAY_Strikeforce_NATIVE_N29.bat |  |
| native_n2b | 7206DAE9CE471B1C4A789CD50AE39ABD | PLAY_Strikeforce_NATIVE_N2B.bat | bisect build: M1 alone OK, M2 alone OK |
| native_n3 | 6415AB21B541CCD7F20E70CA13DBF04F | PLAY_Strikeforce_NATIVE_N3.bat | VERIFIED: menus/save/village OK, M1+M2 run natively (0 interpreter entries); crowd not measured |
| native_n30 | 2BE77F7A9BEF60B47B6E9CBC8A6CFC25 | PLAY_Strikeforce_NATIVE_N30.bat |  |
| native_n31 | 23105D168840D75A2BA62FAB7B8D4C0C | PLAY_Strikeforce_NATIVE_N31.bat |  |
| native_n3b | CC307A682B92970A64D124DCD3F3FAE7 | PLAY_Strikeforce_NATIVE_N3B.bat | **BEST CANDIDATE**: menus/save/village verified, 60 fps village; crowd not measured (use SAUD_RECORDER_N3B.bat) |
| rc1 | 131CBF94DA9F84920210F3B733B2FA06 | PLAY_Strikeforce_RC1.bat | CANDIDATE, not run in game yet. Save-protection unit tests 11/11 pass (fixN32_atomicsave/test). Note: n22 vs n31 crowd A |
| rc10 | B0A1AF4CAA8F6CAF23F551C45F227228 | PLAY_Strikeforce_RC10.bat |  |
| rc11 | B8F7BD8080B8CB78D8EF7B8CC0940DB3 |  |  |
| rc12 | D51D165D4A97299B9B556E547E1B48AD | PLAY_Strikeforce_RC12.bat |  |
| rc13 | 69CD0CBAA61FC6947E99C7E1DC3F3C9B | PLAY_Strikeforce_RC13.bat |  |
| rc13_old | 6713C79AC20959C82D5ACBB74798D6E7 |  |  |
| rc14 | E1DE3C49EE5B0F40311B366EB4B29426 | PLAY_Strikeforce_RC14.bat |  |
| rc15 | EE9C2341AB1B94D56AA368CDA7001781 | PLAY_Strikeforce_RC15.bat |  |
| rc16diag | 50E14CDD8B646635EC93184BB16ABB9C | PLAY_Strikeforce_RC16diag.bat |  |
| rc16ip | E326A3E6756D7B7D15657445DE24E4F2 | PLAY_Strikeforce_RC16ip.bat |  |
| rc17 | 47E819E5ADE6972104B3277367EE85DD | PLAY_Strikeforce_RC17.bat |  |
| rc18 | BA6CF0C046C1241F81257C519DC48968 |  |  |
| rc18_menu | 8947C27A09308096A0564C70F41A2E64 |  |  |
| rc2 | B7B9358C7C02CFE3EB28E30690B000CC | PLAY_Strikeforce_RC2.bat | smoke test (sandbox save): menu draws over title + village, navigation, Apply (atomic ini write), Back, live prompt swit |
| rc2_try1 | E00BF7B907BABF55293BAFDDC1E0209B |  |  |
| rc2_try2 | D51B9B16D568C1F70CEFA50635306508 |  |  |
| rc2b | 385353DA2199203901316552AF5DCE50 | PLAY_Strikeforce_RC2B.bat | CANDIDATE, start-up load not yet seen in a log |
| rc3 | E2982240A5805769F6ACA62D60D326FC | PLAY_Strikeforce_RC3.bat | VERIFIED at the title (sandbox): GPU colour target 1920x1080 / 3840x2160 / 7680x4320, depth 3072/6144/12288, present x2  |
| rc3s | 5AFE763BFC5D58CDCA23A193493AABAF | PLAY_Strikeforce_RC3S.bat |  |
| rc4 | B96A1FBED5FC16017956DABC93DC67AA | PLAY_Strikeforce_RC4.bat |  |
| rc4b | E4E9C3FF08935F1B9C600974A177BD3C | PLAY_Strikeforce_RC4B.bat |  |
| rc4c | 4A732ED9041D0DBF220ED3838C909970 | PLAY_Strikeforce_RC4C.bat |  |
| rc5 | C72D72D54BC6465E356A314A4D812E75 | PLAY_Strikeforce_RC5.bat |  |
| rc6 | 5E9927829BEE4E43EBF11251DE5EF0F0 | PLAY_Strikeforce_RC6.bat |  |
| rc7 | DDED95BD13865BB3E82D6D15FBD5BC3D | PLAY_Strikeforce_RC7.bat |  |
| rc8 | 86CD9A464C5E34F82DB1CAAE4C2BECB0 | PLAY_Strikeforce_RC8.bat |  |
| rc9 | 1F010B8AC293A190FC685DAA408110F4 |  |  |

## Open problems, ranked (severity first, then how many other items they unblock)

- **P1** New player path untested in game (name entry native in n30) -- blocks the release criterion 'new + existing player pass'
- **P1** Button prompts not replaced -- needs dumps of the remaining icons (tutorial run) + replacement sets
- **P2** Keyboard/mouse automated test not passing yet -- replay desync before the test; retry queued on n28
- **P2** Missions 48-144 (requests, duels, specials) not swept; bosses not completed -- sweep tool fixed; run per category
- **P2** Candidate builds n24-n30 not promoted; 4K crowd 59.2-59.6 on n24/n26 vs 59.7-59.8 on n22 -- n22-vs-n24 A/B queued
- **P3** 120/144 fps needs render/logic decoupling inside the game's update -- research item

## Failed approaches (do not repeat)
- Walking replays: early failures were TOOL bugs, now fixed (wrong clock; 2-poll holds lost the stick every other poll because cellPad drops the stick on a hold's last poll). Residual open-loop drift handled by nudge + confirm-sequence retries.
- Guard-page tracer from boot (trace_t1: edge pages shared with hot data; trace_t2: still stalls with 0 hits). Arm it only after the save has loaded if retried.
- RPCS3 to import encrypted retail saves: not supported by this RPCS3 build.
- Multithreaded vertex conversion (native_n6, [sf-mtvtx]): only -7 % per draw in the village; conversion is no longer the main per-draw cost. Profile the crowd render thread first (STABILIZATION s.27).
- Fetching psdevwiki: bot check; archive.org fetch refused by policy.

## Tooling pitfalls
- Git Bash (MSYS) rewrites arguments that start with '/' into Windows paths: `--env FS_STACK=/BLUS30471/` arrived as `C:/Program Files/Git/BLUS30471/`. Use `MSYS_NO_PATHCONV=1` or values without a leading slash.
- Writing .bat/.py files through nested shell + Python string escapes corrupts backslashes / CR-LF: write helper scripts with the editor tool (files) instead, use chr(92) for '', keep each file's own line endings.
- The frame log's wall_ms is LOCAL TIME OF DAY in ms (GetLocalTime), not GetTickCount64.
- PAD_FILE (cellPad test input): a hold's LAST poll used to drop the stick (fixed in native_n3b, [sf-n3b]).
- Edit tool refuses files not read in the session: read first (a failed edit + a following build step = wrong output folder).

## Key guest addresses
- 0x00D69038: sfauto/ENGINEERING_JOURNAL.md:50: - The SAVE IMAGE BUFFER is at guest **0x00D69038**, 295,012 bytes = APP.BIN byte for byte (it is the save module's buffer;
- 0x008D3800: sfauto/ENGINEERING_JOURNAL.md:55: - PLAYER POSITION = big-endian float x,y,z at guest **0x008D3800** (static ELF data; copies 0x8D3860/38B0/38F0).
- 0x004A21D0: sfauto/ENGINEERING_JOURNAL.md:54: all save/load module 0x4A21D0..0x4A2F90.
- 0x00817E20: sfauto/ENGINEERING_JOURNAL.md:53: (battle_bench/20261129-040018_devmap1, sf_devmap_analyze). One TOC pointer (r2+0x5DB8, TOC 0x817E20); 8 functions load it,

## Env switches
830 switches; most used in launchers: PS3_GAMEDATA_ROOT, PS3_DEV_FLASH, PS3_HDD0_ROOT, PS3_HDD1_ROOT, PS3_HLE_TOP, PS3_VFS_ROOT, SPU_INTERP_UNLIFTED, PS3_TITLE, PAD_FILE, SF_HLE_LRLOG_DUMP, SF_SPURSFIX, SF_GATEFIX, SF_HIDPI, D3D12_DROP_STATS_EVERY, SF_ATRAC_LOG, SF_SHLOG, FPS_CAP, SF_VOICE_ZLOG, FRAMELOG, FRAMELOG_FILE, FRAMELOG_SLOW_MS, PERF, SF_SHADERCACHE_DIR, SF_ATTR1_SCOPED, FRAMELOG_THREADS

## Last selfcheck
- OK command saud fixdb stats }
- OK command saud tools --json ]
- OK command saud find-spu --help   --resume
- OK command saud formal --help   --timeout TIMEOUT
- OK command saud pipeline --help   --profile PROFILE
- OK command saud prompts --help   --ini INI
- OK command saud build --help   --compile-only
- OK command saud kb --help   --quick
- FAIL evidence Fix DB evidence paths exist 1 missing [('platform.firmware-dependency', 'play_logs/native_n31_20261130-013519_stdout.log')]
- OK launcher PLAY_Strikeforce.bat sfauto\exe_copies\1786_movie_v5\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_1805.bat sfauto\exe_copies\1805\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_1806.bat sfauto\exe_copies\1806\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_1806voice.bat sfauto\exe_copies\1806voice\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_1807trace.bat sfauto\exe_copies\1807trace\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_1810frametime.bat sfauto\exe_copies\1810frametime\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_1810frametimec.bat sfauto\exe_copies\1810frametimec\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_1811combined.bat sfauto\exe_copies\1811combined\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_1812shadercache.bat sfauto\exe_copies\1812shadercache\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_1813shaderwarm.bat sfauto\exe_copies\1813shaderwarm\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_1814audiotiming.bat sfauto\exe_copies\1814audiotiming\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_ATTR1EXP.bat sfauto\exe_copies\1809attr1\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_ATTR1RDC.bat sfauto\exe_copies\1809attr1\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_ATTR1TRACE.bat sfauto\exe_copies\1806voice\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_AUDIO1801.bat sfauto\exe_copies\1801_audio\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_BLACKHANG.bat sfauto\exe_copies\1786_blackhang\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_BLACKHANG_PAD.bat sfauto\exe_copies\1786_blackhang\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_BUNDLE1787.bat sfauto\exe_copies\1787_bundle\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_BUNDLE1787_PAD.bat sfauto\exe_copies\1787_bundle\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_CANDIDATE_G8.bat sfauto\exe_copies\candidate_g8\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_CANDIDATE_G8a.bat sfauto\exe_copies\candidate_g8a\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_CANDIDATE_G8b.bat sfauto\exe_copies\candidate_g8b\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_CANDIDATE_G9.bat sfauto\exe_copies\candidate_g9\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_CLOTHV2ARL_1776.bat sfauto\exe_copies\1776_clothv2_arl\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_CLOTHV2_1775.bat sfauto\exe_copies\1775_clothv2\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_COMBO1799.bat sfauto\exe_copies\1799_combo\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_DIAG1796.bat sfauto\exe_copies\1796_diag\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_DIAG_MTC.bat sfauto\exe_copies\diag_mtc\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_DIAG_N14_GPUTIME.bat sfauto\exe_copies\diag_n14_gputime\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_DIAG_N19_IQ.bat sfauto\exe_copies\diag_n19_iq\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_DIAG_N4B_MTC.bat sfauto\exe_copies\diag_n4b_mtc\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_DIAG_N4B_PROBE.bat sfauto\exe_copies\diag_n4b_probe\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_DIAG_N4B_PROBE2.bat sfauto\exe_copies\diag_n4b_probe2\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_DIAG_N4B_VBD.bat sfauto\exe_copies\diag_n4b_vbd\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_DMAWATCH1740.bat sfauto\exe_copies\1740_halt_diag\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_FACES1760.bat sfauto\exe_copies\1760_faces_fix\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_FIX1545.bat sfauto\exe_copies\1545_lfqsize\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_FIX1650.bat sfauto\exe_copies\1650_ovl1\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_FIX1795.bat sfauto\exe_copies\1795_fix\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_FIX1797.bat sfauto\exe_copies\1797_fix\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_FRONTFACE1784.bat sfauto\exe_copies\1784_frontface\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_GAMMA1801.bat sfauto\exe_copies\1801_gamma\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_GATE1785.bat sfauto\exe_copies\1785_mixfix\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_GATEFIX1793.bat sfauto\exe_copies\1793_gatefix\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_GATEFIX1793_PAD.bat sfauto\exe_copies\1793_gatefix\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_GOLDEN_G1.bat sfauto\exe_copies\golden_g1\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_GOLDEN_G2.bat sfauto\exe_copies\golden_g2\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_GOLDEN_G3.bat sfauto\exe_copies\golden_g3\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_GOLDEN_G4b.bat sfauto\exe_copies\golden_g4b\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_GOLDEN_G5.bat sfauto\exe_copies\golden_g5\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_GOLDEN_G6.bat sfauto\exe_copies\golden_g6\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_GOLDEN_G7.bat sfauto\exe_copies\golden_g7\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_HALTDIAG1740.bat sfauto\exe_copies\1740_halt_diag\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_HIDPI1794_BLACKDIAG.bat sfauto\exe_copies\1794_hidpi\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_HIDPI1794_PAD.bat sfauto\exe_copies\1794_hidpi\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_LIGHT1798.bat sfauto\exe_copies\1798_light\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_LWC1801.bat sfauto\exe_copies\1801_lwc\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_MIXDIAG1785.bat sfauto\exe_copies\1785_mixfix\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_MOVIE1786_TEST.bat sfauto\exe_copies\1786_movie_v5\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_MOVIEV5_PAD.bat sfauto\exe_copies\1786_movie_v5\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N1.bat sfauto\exe_copies\native_n1\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N10.bat sfauto\exe_copies\native_n10\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N14.bat sfauto\exe_copies\native_n14\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N16.bat sfauto\exe_copies\native_n16\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N17.bat sfauto\exe_copies\native_n17\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N18.bat sfauto\exe_copies\native_n18\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N19.bat sfauto\exe_copies\native_n19\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N2.bat sfauto\exe_copies\native_n2\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N20.bat sfauto\exe_copies\native_n20\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N21.bat sfauto\exe_copies\native_n21\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N22.bat sfauto\exe_copies\native_n22\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N23.bat sfauto\exe_copies\native_n23\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N24.bat sfauto\exe_copies\native_n24\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N25.bat sfauto\exe_copies\native_n25\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N26.bat sfauto\exe_copies\native_n26\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N27.bat sfauto\exe_copies\native_n27\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N28.bat sfauto\exe_copies\native_n28\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N29.bat sfauto\exe_copies\native_n29\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N2B.bat sfauto\exe_copies\native_n2b\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N3.bat sfauto\exe_copies\native_n3\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N30.bat sfauto\exe_copies\native_n30\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N31.bat sfauto\exe_copies\native_n31\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N3B.bat sfauto\exe_copies\native_n3b\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N4.bat sfauto\exe_copies\native_n4\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N4B.bat sfauto\exe_copies\native_n4b\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N4BF.bat sfauto\exe_copies\native_n4bf\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N5.bat sfauto\exe_copies\native_n5\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N6.bat sfauto\exe_copies\native_n6\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N8.bat sfauto\exe_copies\native_n8\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N8F.bat sfauto\exe_copies\native_n8f\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N9.bat sfauto\exe_copies\native_n9\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_NATIVE_N9B.bat sfauto\exe_copies\native_n9b\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_PACING1801.bat sfauto\exe_copies\1801_pacing\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_PACING1802.bat sfauto\exe_copies\1802_pacing\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_PUTINPUTS1760.bat sfauto\exe_copies\1760_putinputs\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_PUTWATCH1750.bat sfauto\exe_copies\1750_putwatch\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC1.bat sfauto\exe_copies\rc1\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC10.bat sfauto\exe_copies\rc10\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC12.bat sfauto\exe_copies\rc12\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC13.bat sfauto\exe_copies\rc13\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC14.bat sfauto\exe_copies\rc14\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC15.bat sfauto\exe_copies\rc15\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC16diag.bat sfauto\exe_copies\rc16diag\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC16ip.bat sfauto\exe_copies\rc16ip\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC17.bat sfauto\exe_copies\rc17\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC2.bat sfauto\exe_copies\rc2\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC2B.bat sfauto\exe_copies\rc2b\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC3.bat sfauto\exe_copies\rc3\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC3S.bat sfauto\exe_copies\rc3s\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC4.bat sfauto\exe_copies\rc4\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC4B.bat sfauto\exe_copies\rc4b\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC4C.bat sfauto\exe_copies\rc4c\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC5.bat sfauto\exe_copies\rc5\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC6.bat sfauto\exe_copies\rc6\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC7.bat sfauto\exe_copies\rc7\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RC8.bat sfauto\exe_copies\rc8\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RELEASE_N19.bat sfauto\exe_copies\native_n19\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RELEASE_N22.bat sfauto\exe_copies\native_n22\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RINGLIMIT1760.bat sfauto\exe_copies\1760_faces_fix\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RINGWATCH1760.bat sfauto\exe_copies\1760_putinputs\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RINGWATCHB1760.bat sfauto\exe_copies\1760_putinputs\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RUNC1760.bat sfauto\exe_copies\1760_faces_fix\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RUND1760.bat sfauto\exe_copies\1760_faces_fix\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_RUNE1760.bat sfauto\exe_copies\1760_faces_fix\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_SCISSOR1803.bat sfauto\exe_copies\1803_scissor\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_SCOPED1810_RDC.bat sfauto\exe_copies\1810scoped\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_SFRACE.bat sfauto\exe_copies\1786_sfrace\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_SHADOW1780.bat sfauto\exe_copies\1780_shadowfix\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_SHADOW1800.bat sfauto\exe_copies\1800_shadow\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_SPURSFIX1791.bat sfauto\exe_copies\1791_spursfix\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_SPURSFIX1791_PAD.bat sfauto\exe_copies\1791_spursfix\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_STUBS1792.bat sfauto\exe_copies\1792_stubs\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_STUBS1792_PAD.bat sfauto\exe_copies\1792_stubs\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_SYS1804.bat sfauto\exe_copies\1804_sys\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_TEST1785.bat sfauto\exe_copies\1785_mixfix\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_TRACE_T1.bat sfauto\exe_copies\trace_t1\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_TRACE_T2.bat sfauto\exe_copies\trace_t2\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_VOICEDIAG1786.bat sfauto\exe_copies\1786_voicediag\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_VOICEDIAG1786_PAD.bat sfauto\exe_copies\1786_voicediag\MyGameRecomp.exe
- OK launcher PLAY_Strikeforce_VOICETRACE.bat sfauto\exe_copies\1808voice\MyGameRecomp.exe
- OK tests unit tests (tests/) OK
- FAIL patches registered patches replay 21 pass, 1 fail ['fixN32_atomicsave:atomicsave'], 29 legacy without input
- OK knowledge knowledge files up to date 
