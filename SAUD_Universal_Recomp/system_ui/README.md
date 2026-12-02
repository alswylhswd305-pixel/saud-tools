# SAUD System UI

One native PC overlay that stands in for the PS3 system services a converted game expects from the
console: the PS button menu (XMB), message dialogs, the on-screen keyboard, the save list and trophy
notifications. Game-agnostic, built for every converted game by default (2026-12-02), and outside the base
game build: it is its own exe in `build_system_ui/`.

Style: the Strikeforce `[sf-options]` / `[sf-osk]` look (dark slate `RGB(22,31,41)`, thin gold frame
`RGB(201,170,104)`, cream text `RGB(242,230,201)`), drawn with GDI in its own windows, so opening and
closing is instant and the game's swap chain is never touched.

## Turning it on

| What | How |
|---|---|
| Build it in | cmake `-DPORT_EXTENSIONS=<this folder>/saud_system_ui.cmake -DSAUD_SYSTEM_UI=ON` |
| Engine | ON by default: `python -m saud convert <game>` (and the "SAUD System UI" box, ticked, in the AutoConverter window) runs stage `system_ui` last, in its own folder `build_system_ui/`, and copies `SDL3.dll` next to that exe. Once it boots, `PLAY_<TITLE>.bat` starts it (`PLAY_<TITLE>_SystemUI.bat` = the same; `PLAY_<TITLE>_Base.bat` = the base exe without the overlay). `--no-system-ui` (or unticking the box) skips it |
| Switch it off in a built exe | environment `SAUD_SYSTEM_UI=0` (nothing is registered, no thread starts) |

Without `-DSAUD_SYSTEM_UI=ON` nothing of this folder is compiled. The base build (`build/`, the n22
`runtime_layer/`, the HLE pack, `SAUD_FEATURES=OFF`) is unchanged: the extension only adds its own
object library to the game target and does not change any other file's compile flags.

## Components

| Component | What it does | Replaces |
|---|---|---|
| Quick Menu | F10 or the Guide/PS button opens and closes it; Esc, B or Circle closes it. Resume, Settings, Saves, Exit Game. While it is open the game's pad input is held neutral. | PS button / XMB |
| Quick Settings | Display mode (windowed / borderless, live), window size (live), render resolution 1x-4x (next launch: `SF_HIDPI=1` + `SF_RENDER_SCALE=N`, the backend's native render-scale path, lowered by the backend until the monitor holds the image), VSync and frame-rate cap (next launch: `D3D12_VSYNC`, `FPS_CAP` of the n22 backend), HDR shown as "Not available" (information row, not a switch), master volume (live, the process's Windows audio session), button prompts Automatic / PlayStation / Xbox / Keyboard & Mouse (live), Esc key = game pause (START), trophy notifications. Saved to `saud_settings.ini`. | - |
| Exit Game | Two steps (menu item, then a confirmation whose default is Back). Saves the settings and calls `ps3_host_quit` (REQUEST_EXITGAME to the game's sysutil callbacks, then the normal exit). | XMB "Quit Game" |
| Message dialogs | `cellMsgDialogOpen2/Open/Close/Abort/ProgressBar*`: Yes/No, OK, progress and notice dialogs drawn in the overlay; the answer goes back through the game's own callback. | headless auto-answer |
| Keyboard dialog | `cellOskDialogLoadAsync/UnloadAsync/GetInputText/Abort/DisableDimmer`: real text input (keyboard incl. IME and paste, mouse, controller key grid). Sends the normal sysutil events 0x0502 LOADED, 0x0503 FINISHED, 0x0504 UNLOADED. | `strikeforce_osk.inc` auto-answer |
| Saves | Lists the save folders in `PS3_SAVEDATA_DIR` (title, details, date, size, icon). Back up a save (copy into `saves_backup/`, never overwriting), open the folder. Read-only for the game's data: the game's own save/load callbacks are untouched. | XMB save list |
| Trophy toast | Watches the runtime's trophy store (`<PS3_GAMEDATA_ROOT>/trophies/*.json`) and shows a short, click-through notification with the trophy's name from the game's `TROPDIR/<id>/TROPHY.TRP`. | XMB trophy popup |

## Automated tests stay unattended

The dialogs stay headless (the old behaviour, untouched) when any of these is set:
`MSGDIALOG_ANSWER`, `OSK_AUTO_TEXT`, `SF_OSK_TEXT`, `SAUD_SETTINGS_OFF`, `PAD_FILE`, `PAD_SCRIPT`,
`PAD_AUTOPRESS`, `YDKJ_INJECT_PAD`, `SAUD_TEST`. The engine's `run_test` / `play_test` set
`MSGDIALOG_ANSWER=yes` (the runtime's own default answer) and `SAUD_SETTINGS_OFF=1` (saved settings are
not applied). `PS3_HLE_UNRESOLVED=fail` is never touched. The Quick Menu only opens on a key press and
the toast never takes input, so neither can stop a test.

## Files

```
system_ui/
  saud_system_ui.cmake   build extension (PORT_EXTENSIONS), requires -DSAUD_SYSTEM_UI=ON
  README.md              this file
  src/sysui.h            internal interface shared by the sources
  src/sysui_core.cpp     port-extension lifecycle (prepare/start/frame_poll/stop), game-window hook, window mode
  src/sysui_hle.cpp      HLE overrides: cellPadGetData wrapper, cellMsgDialog*, cellOskDialog*, sysutil pump
  src/sysui_ui.cpp       UI thread: overlay windows, screens, input routing
  src/sysui_draw.h       theme colours + drawing helper interface
  src/sysui_draw.cpp     theme + GDI drawing helpers
  src/sysui_settings.cpp saud_settings.ini load/save, start-up environment
  src/sysui_platform.cpp controllers (XInput incl. Guide, SDL3 if loaded), audio session volume, DPI
  src/sysui_saves.cpp    save folder scan (PARAM.SFO), ICON0 decode (WIC), backup copy
  src/sysui_trophy.cpp   trophy store watcher, TROPHY.TRP / TROP.SFM names
  src/sysui_logic.cpp    pure logic (unit tested): config decision, ini, OSK editing, PSF, TRP, pad neutralising
  tests/test_sysui_logic.cpp   unit tests of sysui_logic.cpp (built and run by ../tests/test_system_ui.py)
  tests/sysui_render_preview.cpp  developer harness: runs the real dialog/keyboard handlers against stubbed runtime
                               calls, checks the callbacks, events and result text, and renders every screen to PNG
                               over a game frame (no game, no GPU). Usage: sysui_render_preview <out_dir> [bg.png]
```

Engine side (`saud/autoconv.py`): stage `system_ui` (`st_system_ui`, after `features`), option `--system-ui`
(GUI box), `_boot_env` writes `MSGDIALOG_ANSWER=yes` + `SAUD_SETTINGS_OFF=1` for every test boot, and
`_write_launcher` adds `PLAY_<TITLE>_SystemUI.bat` when the stage has built its exe.

## Keys and buttons

| | Keyboard | Xbox pad | PlayStation pad (SDL3) |
|---|---|---|---|
| Open / close the Quick Menu | F10 | Guide | PS |
| Button prompts shown (Automatic) | Enter / Esc keys | Ⓐ Ⓑ Ⓧ Ⓨ | ✕ ○ □ △ |
| Choose | arrows (mouse: hover) | D-pad / left stick | D-pad / left stick |
| Select / change | Enter, Space (mouse: click) | A | Cross |
| Back / close | Esc, Backspace (right click) | B | Circle |
| Keyboard dialog | type (IME, Ctrl+V), Enter = Done, Esc = Cancel | A type, X delete, Y space, Start done, LB/RB caret, B cancel | same positions |

With the menu closed, Esc is the game's own pause (START), unless switched off in Settings. The Esc key itself is
then not passed to the game window (the SDK's D3D12 backend would close the game on it). With `SF_ESC_QUIT=1` the
overlay leaves Esc alone, so it quits as that switch asks.

## Button prompts and controllers

Settings > Button prompts: **Automatic** (default), PlayStation, Xbox, Keyboard & Mouse. Automatic shows the
style of the device used last (keyboard / mouse in the overlay, a button on a controller at any time); before
anything is used, and whenever a controller is plugged in, the connected controller's style. The family comes from
XInput (Xbox) and, when the game loaded SDL3.dll, from `SDL_GetGamepadType` (DualShock 3 / 4 and DualSense =
PlayStation; other pads use the A/B/X/Y positions). Log: `controllers: connected = ...`, `prompts: ...`.

What this changes: the overlay's own screens (Quick Menu, Settings, Saves, Exit Game, message dialogs, keyboard
dialog). What it does not change: the button pictures the game draws itself (its HUD, tutorials, menus). Those are
PS3 textures inside the game's data; swapping them needs a per-game texture replacement pack (the Strikeforce
`SF_PROMPTS` texture swap is keyed to that game's textures and is not part of this module).

Controllers in the game itself: the runtime layer's cellPad reads XInput pads, and SDL3 pads (DualSense,
DualShock 4, others) when `SDL3.dll` is next to the exe. The engine copies SDL3.dll (official 3.4.20 x64) next to
the System UI exe; the base exe stays XInput-only. `SF_SDL3_OFF=1` switches SDL3 off at run time.

## Hook plan (no change to any existing source)

| Hook | Where | Why it is safe |
|---|---|---|
| `port_extension_register` (static constructor) | template `port_extension.h` | official extension point; null slots when not built in |
| `prepare()` -> `ps3_hle_register_ctx` | before `ps3_load_prx_modules` | the context-handler table is searched first-registered-first, so these win over the HLE pack's `sf-pad` / `sf-osk` and the SDK's table entries. Registered only when the overlay owns that service (see the test rule above) |
| `cellSysutil_set_osk_pump` | `libs/system/cellSysutil.c` | runs on the guest thread inside `cellSysutilCheckCallback`, so sysutil events are queued on the thread that drains them |
| `cellPadGetData` wrapper | NID 0x8B72CDA1 | calls the runtime layer's own `cellPadGetData` first, then neutralises buttons/sticks while an overlay takes input (and until the buttons are released), and turns a fresh Esc into START. Not registered when `SF_PADMAP` is set (that remap owns the same NID) |
| game window subclass | installed from `frame_poll` on the window's own thread | eats F10 (no system-menu modal loop), forwards keys/characters to the overlay only while it takes input; everything else goes to the backend's window procedure unchanged |
| window mode | `frame_poll` on the window's thread | style + position only; the swap chain (DXGI_SCALING_STRETCH) is never touched |

Threads: the overlay has its own UI thread (per-monitor DPI aware, crisp text). Guest threads only take
a short mutex to hand over dialog state; the window thread only does atomics and `PostMessage`. No lock
is ever held across swap-chain or present work.

## Log lines (stderr, `[saud-sysui] `)

`on: ...` / `off: ...` (what the overlay owns and why), `hle: ...`, `settings: ...` (file, applied values,
every change made in Settings), `ready: ...`, `game window hooked ...`, `screen: <name>` (every change of
what is on top: Quick Menu, Settings, Saves, Exit Game confirm, Exiting, message dialog, notice, keyboard
dialog, none), `input: keyboard | mouse | controller (XInput) | controller (SDL3, PlayStation buttons)` (each change
of the device that drives the overlay, so a log shows who made the choices), `Esc: START given to the game ...`, `osk: ...`, `msg dialog answered: ...`, `saves: ...`,
`trophy toast: ...`, `Exit Game chosen ...` (then the runtime's `[quit] requested (SAUD System UI: Exit Game)`).
The dialog handlers keep the runtime's own `[cellMsgDialog] ...` lines on stdout.

## Not done (honest list)

- Loading a save from the Saves view: a PS3 game loads through its own menu and callbacks, so the view
  does not pretend to; it shows, backs up and opens the folder.
- Render resolution is not live: the n22 backend reads `SF_RENDER_SCALE` once when it creates the device, so the
  menu saves it and says "Applies at next launch". Above 1x the backend's sharp fullscreen (`SF_HIDPI`) owns the
  window, so Display mode / Window size are locked while it is active. Not yet measured on every game.
- HDR is not offered as a switch: the n22 backend presents an 8-bit SDR swap chain with no HDR10 / scRGB path.
  Real HDR needs the HDR backend work (R10G10B10A2 swap chain + `DXGI_COLOR_SPACE_RGB_FULL_G2084_NONE_P2020` + a PQ
  encode pass), which exists only in the Strikeforce rc17/rc18 backend patch chain (`[sf-dhx]`), not in the shared
  runtime layer. Brightness / gamma has no backend path either and is not shown.
- Button prompts change the overlay only, not the game's own PS3 button textures (see above).
- The trophy toast shows only what the runtime's trophy store records (no platinum computation).
