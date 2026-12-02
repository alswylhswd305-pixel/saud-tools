# WO3U (Steam, WO3U.exe 1.0.0.1): how the frame rate and the >60 Hz bugs work

These findings come from running the game with the diagnostic DLL. RVAs are into WO3U.exe as loaded; the file on disk is SteamStub-wrapped (`.bind` section), so the code is analyzed only in memory. The image dump stays local in `research/private_noship/` and is never shipped.

## Frame limiter (main loop, function 0x2E0EE0)

The loop is a busy-wait:

```
target = last + QPF * N / 60.0
do { Sleep(0); t = GetTime(); } while (t < target)
```

- `GetTime` (0x566F10) returns QueryPerformanceCounter.
- The `Sleep(0)` call returns to 0x2E1728. RDI holds the target.
- Measured: about 9.8 million `Sleep(0)` and QPC calls per second, about 115% of one CPU core.

`N` is the frame divisor:
- It is stored at 0xBA536C; the requested value is at 0xBA5368.
- It is 1 in gameplay (60 fps) and 2 in pre-rendered movies (30 fps, which also use Present sync interval 2).
- The derived 60/N is stored as an integer at 0xBA5374 and as a float at 0xBA5370.

## Why native fps above 60 cannot be unlocked directly

- `N` is read at 606 code sites:
  - About 300 use it as a float multiplier (`cvtsi2ss`).
  - About 100 add it to integer frame counters (`add eax, N`).
- Logic, animation and timers advance a fixed step per frame. More frames per second makes the game faster, the same as the PS3 Strikeforce finding.
- `N` is an integer, so a half step (120 fps) is not possible without rewriting the integer-counter sites.
- Native frames above 60 therefore need render-side interpolation: the frame's D3D11 command stream re-issued with in-between constants. This is the same design as Strikeforce `fixN49_interp/FINDINGS.md`.

## Root cause of the >60 Hz Musou / effect bug

- `DwmGetCompositionTimingInfo` is called from two places:
  - 0x53D71F: the refresh rate for the swap-chain mode.
  - 0x544088: stores `rateRefresh` as a float at `device + 0x30C8`.
- 25 sites read `device + 0x30C8`, for example 0x29B300: `dt = N / refresh`.
- At 144 Hz the effect step is 1/144 while frames take 1/60.

The fix reports 60/1 from the hooked import. The real refresh rate is still used for the display mode, through the `ResizeTarget` and `SetFullscreenState` hooks.

A/B evidence (same inputs, Ma Chao's Musou, display at 144 Hz, frames 1–3 after B):
- Fix off: the green Musou slash and sparks are missing.
- Fix on: they render.
- Screenshots: `tests/shots/ab_123.png` (fix off at 144 Hz, fix on with the display at 60 Hz) and `tests/shots/on2_123.png` (fix on, 144 Hz).

## Pacing and latency

All measurements are from DXGI frame statistics in a Free Mode battle (Battle of Yiling) at 3840x2160.

| config | native fps | refreshes per frame | present to display | game CPU |
|---|---|---|---|---|
| stock, fullscreen 144 Hz | 60.00 | 2:180 / 3:120 per 5 s (judder) | 6.4 ms | ~115% of a core |
| fix, blt model, 120 Hz, vsync-locked | 60.00 | 2:300 (even) | ~16 ms | ~50% |
| fix, flip model, 120 Hz, vsync-locked | 60.00 | 2:296–301 in 6 of 7 windows | 2–5 ms | ~50% |

## NVIDIA Smooth Motion

- Set 0xB0CC0875 = 7 on the driver profile "WARRIORS OROCHI 3 Ultimate Definitive Edition".
- It generates nothing for this DX11 game on driver 621.40:
  - 30 fps movie: 30.1 distinct images/s on screen.
  - Gameplay: about 57 distinct images/s.
- This holds with the mod disabled, in borderless and in fullscreen, and with the blt or the flip model.

## Native in-between frames (dev build, 2026-12-01, not released)

Architecture: src/ctxwrap.c, src/interp11.c and src/interp11_present.c.

How it works:
- The game gets a wrapper context, because the D3D11 runtime rewrites the per-object vtable of the context.
- Every call between two Presents is recorded.
- Buffer writes go through CPU shadow memory.
- At Present(N), the frame is replayed from its saved start state. Constant uploads are blended with frame N-1, matched by buffer, consuming-draw signature and nearest instance data.
- The in-between frame is presented, then frame N.

Safety:
- An exception inside the in-between renderer switches the feature off.
- A GPU image check (60x33 mips) rejects any in-between frame that is further from N-1 or N than those two frames are from each other; frame N is shown instead.

Measured in a windowed sandbox at 1920x1080 on a 144 Hz desktop:
- Native fps stays at 60.00.
- On screen: 114 updates/s, 96.6 distinct images/s.
- Cost: 1.9-3.5 ms per in-between frame, including the check.
- Pure replay (t=1) reproduces frame N exactly (0 of 18 differ).

Open problems:
- During combat the safety check rejects 15-50% of in-between frames.
- Camera snaps can still produce out-of-range frames; the check catches them.
- The 144 / 240 / uncapped modes (several in-between frames, time-based t) are not implemented.
- The in-game menu is not implemented.
- Exclusive fullscreen is not retested; tests now run windowed only, at the user's request.

## Crash when switching out of exclusive fullscreen (stock game bug, 2026-12-01)

The user's own session crashed at 17:43 after leaving exclusive fullscreen and re-entering it.
- Access violation on the game's render thread (entry 0x757F71).
- `PSSetShaderResources` (d3d11 `SetShaderResources_<2,4>`) receives a garbage view pointer, read from the game's render command data, called from 0x5574A5.

Reproduced in the sandbox: exclusive fullscreen at 3840x2160, then Alt+Tab. The crash comes 1 s after the first focus switch, on the `ResizeBuffers` the switch triggers.

| sandbox config | result |
|---|---|
| v1.0 defaults (flip model on) | crash, same stack as the user's |
| flip model off, other fixes on | crash |
| all fixes off (stock behaviour, pass-through hooks only) | crash: the game's render code calls `GetResource` on a freed depth-stencil view (0x558777) |

Conclusion: the stock game's render thread keeps using views that are freed when it leaves exclusive fullscreen. The mod does not cause it.

Workarounds:
- Don't Alt+Tab out of exclusive fullscreen.
- Possible mod feature: keep the swap chain windowed at desktop size (borderless) so focus changes never resize the buffers.

Test scripts: `tests/fs_focus.ps1` and `tests/focus_cycle.py`. They always restore the sandbox to windowed mode. The test scripts now refuse to start while any WO3U is running.

## 30 fps mode and the in-game menu (1.1.0, 2026-12-01)

The frame divisor request at 0xBA5368 is written as 2 on every Present. This is the engine's own half-rate mode: the limiter waits two 60 Hz periods and every step multiplies by N.

Battle clock check (pause screen after the same ~40 s of real time):
- 60 fps: 59'20"56 remaining.
- 30 fps: 59'20"50 remaining.

Game speed is preserved.

The counter at 0xC07344 (`add N`) does not advance during battle, so it is useless as a tick gauge.

The in-game menu (`src/overlay.c`):
- Text is drawn with GDI into a DIB, uploaded to a dynamic texture, and drawn with shaders compiled at start-up by `d3dcompiler_47.dll`.
- Input is blocked while the menu is open: XInputGetState (ordinal 2) returns idle, and DirectInput8 `GetDeviceState` / `GetDeviceData` return nothing.

Measured:
- VSync off (ALLOW_TEARING): 60.00 fps, present-to-display latency 0.3 ms.
- Menu test: every setting changed, closed and saved to the ini, in windowed mode.

## Combat in-between bug found, high rates unlocked (1.2.0, 2026-12-01)

Root cause of the bad combat in-between frames:
- `ip_blend1` took frame N's value for any element that changed by more than 1000.
- Character constant buffers hold a camera matrix whose translation terms cancel world coordinates of about 60000. During a normal ~1° camera turn the x term moves about 2000 (-18796 -> -16734) while the rotation terms move about 0.03.
- So the translation came from N while the rotation was blended. Every character was displaced by about 40% of the screen width; the camera itself was fine.
- Found by redrawing a rejected frame with one 257-512 byte upload unblended at a time (dev option `IpRejDiag`).
- Fix: no size limit on the change; only non-finite values and denormal-coded integers keep N's value. Also new: if any block of an upload jumps, the whole upload keeps N's values (`WholeUploadJump`), and ambiguous instance pairs are kept unblended (`AmbiguityPercent`).
- A partial combat run after the fix had 0 rejections in the windows that used to have about 70. The full combat test was stopped at the user's request.

1.2.0 changes (built and installed at the user's request, not tested here; the user tests it):
- `FrameRateLimit` 120 / 144 / 240 / 0 (unlimited) installs the in-between engine at start-up. The game stays at 60.
- n generated frames per game frame at t = k/(n+1): 120 -> 1, 144 -> 1, 240 -> 3, unlimited -> 3.
- With VSync on, n is capped at refresh/60 - 1. On a 144 Hz desktop that is 1, so every high option shows up to 120 frames/s.
- With VSync off, generated frames are spaced evenly within the 16.7 ms game frame.
- The menu and counter are drawn on generated frames too.

## Options screen detection (1.3.0, 2026-12-01)

Found by comparing snapshots of the game's writable image sections (dev automation command `dump`) across screens: title, main menu, Options, Display page, Gallery, battle, pause and in-battle Options.

- [0xC07484] is the current screen id: 72 Options (top level, main menu and battle), 29 Display page, 30 Gallery, 39 pause, 1 playing, 0 title.
- It stays 72 after Options closes to the main menu. There the sub-menu flags [0xC07138] (256 when a sub-menu is open, 32 otherwise) and [0xC07120] (0 / 3) tell the two apart.
- Detector: screen id 72, and either the sub-menu flags are set (main menu) or the pause menu was seen just before (battle).
- Verified on 9 screens with no false shows.

The 1.2.0 crash at the first movie was in the Steam overlay, reached through my DirectInput GetDeviceData hook. Cause: one stored original for several DirectInput function tables. Fixed by keeping the originals per table.
