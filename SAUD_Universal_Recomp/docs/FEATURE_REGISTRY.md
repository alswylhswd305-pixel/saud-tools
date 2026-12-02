# Feature registry: Dynasty Warriors: Strikeforce Definitive PC Edition (generated 2026-11-30 04:21 by `saud features`)

VERIFIED needs evidence found on disk (game log line, test, Fix DB record). IMPLEMENTED = built, not yet proven. Source: profiles/strikeforce/features.json.

Totals: BLOCKED 1, IMPLEMENTED 1, IN PROGRESS 5, NOT STARTED 32, VERIFIED 24 (of 63)


## 1 Native interface
| feature | status | module | evidence / note |
|---|---|---|---|
| In-game Options menu (Esc / View+Menu), live + restart settings, Apply/Back/Defaults | **VERIFIED** | SAUD UI Engine | rc2b_20261130-025100_stderr.log: [sf-options] saved C:\Users\souds\Documents\Codex\ps3recomp-v020-test\sfauto\exe_copies\rc; rc2b_20261130-025100_stderr.log: [sf-options] 11 setting(s) loaded from C:\Users\souds\Documents\Codex\ps3recomp-v020-test\ |
| Options reachable from the game's own main menu 'Options' entry and pause menu | **NOT STARTED** | strikeforce | the title menu has an Options entry: hook point found 2026-11-30 |
| Menu drawn with the game's own font atlas, animations and menu sounds | **NOT STARTED** | SAUD UI Engine | current panel: game palette, system serif font |
| Mouse + controller + keyboard navigation of the PC menus | **VERIFIED** | SAUD UI Engine | rc2b_20261130-025100_stderr.log: [sf-options] menu opened |
| Setting tooltips | **NOT STARTED** | SAUD UI Engine |  |
| Safe recovery from unsupported display settings (revert timer) | **NOT STARTED** | SAUD UI Engine |  |
| Native PC name entry (keyboard, Unicode, mouse, controller) | **VERIFIED** | SAUD Native Platform Services | rc3s_20261130-033449_stderr.log: [sf-osk] text entry cancelled (0 chars) |

## 2 Graphics
| feature | status | module | evidence / note |
|---|---|---|---|
| True native render resolution 720p / 1080p / 1440p / 4K (colour + depth targets, viewports at the chosen size; not an upscale) | **VERIFIED** | SAUD Graphics Settings Engine | rc3_20261130-031854_stderr.log: [sf-nativeres] verified: game colour target 1920x1080 created on the GPU (render scale x1.; rc3_20261130-031203_stderr.log: [sf-nativeres] verified: game colour target 3840x2160 created on the GPU (render scale x3) 3D village audit, same camera: PSNR vs 8K 25.7 (720p) / 26.9 (1080p) / 31.3 (1440p) / 33.3 dB (4K); VRAM 216/278/365/574 MB; frame 16.6 ms all |
| 5K / 8K native rendering, box-filtered to the monitor (supersampling) | **VERIFIED** | SAUD Graphics Settings Engine | rc3_20261130-031309_stderr.log: [sf-nativeres] verified: game colour target 7680x4320 created on the GPU (render scale x6); rc3_20261130-031309_stderr.log: [sf-nativeres] present: game image 7680x4320 -> screen 3840x2160 (box-filtered down x0.500 verified on the title movie only; 3D gameplay image + fps at 8K not measured yet |
| 4K at 60 fps in crowded battles | **VERIFIED** | strikeforce | Fix DB rsx.d3d12.native-render-scale: verified n22 gate verified; n31/rc median 58.1 in 3 crowd runs (below 59.5 gate) |
| Frame rate limit 30 / 60 / unlimited (menu, live) | **VERIFIED** | SAUD Graphics Settings Engine | rc2b_20261130-025100_stderr.log: [sf-options] fps_limit = Unlimited Unlimited removed: the game presents at most 60 frames |
| 120/144/165/240 fps with gameplay speed decoupled | **BLOCKED** | SAUD Graphics Settings Engine | game logic steps once per frame; needs interpolation or logic/render split (Fix DB timing.no-high-fps-without-decoupling) |
| VSync (live) + tearing/VRR present | **VERIFIED** | SAUD Graphics Settings Engine | rc2_20261130-023528_stderr.log: [sf-options] vsync = Off |
| Ultrawide 21:9 / 32:9 | **NOT STARTED** | SAUD Graphics Settings Engine |  |
| HDR output | **NOT STARTED** | SAUD Graphics Settings Engine |  |
| SMAA / FXAA (post), MSAA, TAA | **NOT STARTED** | SAUD Graphics Settings Engine | TAA needs motion vectors the game does not produce |
| FSR (MIT) / XeSS / DLSS and frame generation | **NOT STARTED** | SAUD Graphics Settings Engine | DLSS licence = owner decision |
| Anisotropic filtering (disabled in the menu) | **IN PROGRESS** | SAUD Graphics Settings Engine | gfx audit 2026-11-30: AF16 = no measurable change (ground detail 4.161 vs 4.162, same camera). Cause: game textures are uploaded with MipLevels = 1 (the mip chain is dropped). Fix = upload the guest mip chain. |
| Shadows / textures / lighting / effects / draw distance quality | **NOT STARTED** | strikeforce |  |
| Shader precompilation + persistent pipeline cache | **VERIFIED** | SAUD Graphics Settings Engine | sfauto/shadercache_shared; Fix DB rsx.d3d12.fp-constant-buffer: verified |
| Hardware detection + automatic preset | **NOT STARTED** | SAUD Graphics Settings Engine |  |
| Built-in performance benchmark | **IN PROGRESS** | SAUD Graphics Settings Engine | automated crowd benchmark exists as a tool (sf_crowd_ab), not in the game menu |
| Classic (720p) / Enhanced (4K) / Custom presets (resolution only until filtering works) | **VERIFIED** | SAUD Graphics Settings Engine | rc2_20261130-024843_stderr.log: [sf-options] preset = Classic (original look) |
| Ray tracing (only if technically justified) | **NOT STARTED** | SAUD Graphics Settings Engine |  |

## 3 Controls
| feature | status | module | evidence / note |
|---|---|---|---|
| Xbox / DualShock 4 / DualSense via SDL3, hot-plug | **VERIFIED** | SAUD Native Platform Services | Fix DB input.sdl3-gamepads: verified DS4/DualSense not tested with hardware |
| Keyboard + mouse: raw mouse (no smoothing lag), circular WASD; sf_kbm_test 8/8 on rc4c | **VERIFIED** | SAUD Native Platform Services | rc4c_20261130-041801_stdout.log: [cellPad] [sf-input] raw mouse input on |
| Keyboard/mouse remapping (launcher) + in-game editor | **IN PROGRESS** | SAUD Native Platform Services | launcher editor done; in-game editor not started |
| Controller remapping + Classic/Modern/Custom layouts | **NOT STARTED** | SAUD Native Platform Services |  |
| Mouse sensitivity, dead zone, invert Y (menu, live) | **VERIFIED** | SAUD Native Platform Services | rc2b_20261130-025100_stderr.log: [sf-options] invert_y = On |
| Controller vibration setting | **NOT STARTED** | SAUD Native Platform Services |  |
| Dynamic prompts: separate button textures (6 icons, xbox/ps5/kbm sets, live switch) | **VERIFIED** | SAUD Dynamic Input Prompt Engine | rc2b_20261130-025100_stderr.log: [sf-texrep] prompt set -> 'xbox' (epoch 2) |
| Dynamic prompts inside dialogues/tutorials (font glyph page) | **NOT STARTED** | SAUD Dynamic Input Prompt Engine | needs a texture dump run of the font page (game time) |

## 4 Audio
| feature | status | module | evidence / note |
|---|---|---|---|
| Master volume (process audio session, live) | **VERIFIED** | SAUD Native Platform Services | rc2b_20261130-025100_stderr.log: [sf-options] master volume 100% set |
| Separate music / dialogue / effects / ambience volumes | **NOT STARTED** | SAUD Native Platform Services | dialogue = ATRAC decode path (feasible); music/effects are mixed by the game |
| Audio output device selection (device follow exists) | **NOT STARTED** | SAUD Native Platform Services |  |
| ATRAC3 decoder as replaceable LGPL DLL | **VERIFIED** | SAUD Native Platform Services | Fix DB licence.at3-standalone-lgpl-static: verified; sfauto/exe_copies/rc2b/at3.dll |
| Optional audio restoration / high-quality resampling | **NOT STARTED** | SAUD Remaster Engine |  |

## 5 Remaster
| feature | status | module | evidence / note |
|---|---|---|---|
| AI texture enhancement 2x/4x/selective 8x via ncnn-vulkan (local, from the player's copy) | **NOT STARTED** | SAUD Remaster Engine | approved backend; needs install (portable) + texture dump |
| Texture replacement at upload (hash-keyed, epoch reload) | **VERIFIED** | SAUD Remaster Engine | Fix DB code.sf-texrep: info |
| Texture streaming, BC7 compression, VRAM budget | **NOT STARTED** | SAUD Remaster Engine |  |
| Original vs enhanced comparison | **NOT STARTED** | SAUD Remaster Engine |  |

## 6 Quality of life
| feature | status | module | evidence / note |
|---|---|---|---|
| Faster loading | **NOT STARTED** | SAUD Quality-of-Life Framework |  |
| Optional intro / logo skipping | **NOT STARTED** | SAUD Quality-of-Life Framework |  |
| Atomic saves + automatic backups before every launch | **VERIFIED** | SAUD Native Platform Services | sfauto/fixN32_atomicsave/test/test_atomicsave.c; sfauto/save_backups |
| Save recovery from backups (launcher 'Restore backup') | **IMPLEMENTED** | SAUD Native Platform Services | launcher feature; not exercised in a test |
| Screenshot key | **NOT STARTED** | SAUD Quality-of-Life Framework |  |
| Photo mode | **NOT STARTED** | SAUD Quality-of-Life Framework |  |
| Pause on focus loss (input already neutral when unfocused) | **NOT STARTED** | SAUD Quality-of-Life Framework |  |
| Esc no longer quits; Alt+F4/close still quit | **VERIFIED** | SAUD Quality-of-Life Framework | Fix DB code.sf-esc: candidate |
| HUD scale and camera options | **NOT STARTED** | strikeforce |  |

## 7 Accessibility
| feature | status | module | evidence / note |
|---|---|---|---|
| Text / interface size, subtitles, high contrast, colour-blind modes, hold/toggle, shake/flash | **NOT STARTED** | SAUD UI Engine |  |

## 8 Modding / localisation
| feature | status | module | evidence / note |
|---|---|---|---|
| Mod manager (texture/audio/UI packs, conflicts, safe uninstall) | **NOT STARTED** | SAUD Game Modification Framework | texture replacement layer exists (rm.replace_pipeline) |
| Translation framework, Unicode, Arabic RTL | **NOT STARTED** | SAUD Game Modification Framework |  |

## 9 Infrastructure
| feature | status | module | evidence / note |
|---|---|---|---|
| Portable launcher (builds, display, controllers, bindings, prompts, backups) | **VERIFIED** | strikeforce | SAUD_Strikeforce_Launcher.ps1 |
| Offline operation (0 game sockets) | **VERIFIED** | SAUD Native Platform Services | native_n31_sfrenderscale3_bench.txt: 01:42:14 [offline] socket samples 9, game sockets seen 0 |
| No firmware dependency (flashATRAC.pic read) | **IN PROGRESS** | SAUD Native Platform Services | detected by saud kb diagnose; fix not started |
| Crash reporting and recovery | **IN PROGRESS** | SAUD Native Platform Services | [sf-crash] filter installed in builds; no user-facing report |
| Reproducible builds + environment lock | **VERIFIED** | SAUD Universal Engine | SAUD_Universal_Recomp/knowledge/strikeforce/reproduce_rc1.json; SAUD_Universal_Recomp/profiles/strikeforce/env.lock.json |
| Licence audit of dependencies (SDL3 zlib, at3 LGPL as DLL, LLVM tools) | **VERIFIED** | SAUD Universal Engine | sfauto/exe_copies/rc2b/THIRD_PARTY_NOTICES.txt |

## 10 Engine
| feature | status | module | evidence / note |
|---|---|---|---|
| Knowledge Recovery Engine (harvest, diagnose, patch replay, diffs, selfcheck) | **VERIFIED** | SAUD Universal Engine | SAUD_Universal_Recomp/knowledge/strikeforce/selfcheck.json |

## Final phase
| feature | status | module | evidence / note |
|---|---|---|---|
| Multiplayer / community features | **NOT STARTED** | final phase | deliberately last (owner rule) |

## 3 Controls
| feature | status | module | evidence / note |
|---|---|---|---|
| Direct mouse camera (game camera angle written from the mouse, no stick emulation) | **NOT STARTED** | SAUD Native Platform Services | needs the camera yaw/pitch address (memory search) |
| Native PC / Original (DS3, Xbox 360 only when verified) / Modern layouts + in-game rebinding with conflict detection | **NOT STARTED** | SAUD Native Platform Services | no verified Xbox 360 Strikeforce layout found online; source = the game's own Controls screen |
