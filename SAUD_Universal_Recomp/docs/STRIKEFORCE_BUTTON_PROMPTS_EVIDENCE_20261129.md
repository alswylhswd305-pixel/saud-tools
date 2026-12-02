# Strikeforce button prompts: evidence from the game files (2026-11-29)

Sources: decrypted ELF `2026-10-28/task/strikeforce_elf_probe/EBOOT.elf` (read only), the run-time asset cache
`sfauto/state_ringwatch/hdd1/cache/BLUS30471` (146 entries), Capstone disassembly of the PPU code (BSD licence).
No game file was modified.

## 1. Text prompts use an inline icon code
* Every message string lives in the ELF (English, French, German). Control codes: `ESC C<n>` colour, `ESC R` reset,
  **`ESC P <c>` inline button icon**. 335 `ESC P` byte pairs found; about 280 sit inside real text (the rest are code
  bytes that happen to match).
* Examples: `\x1bP6Select Force \x1bP5Select Officer \x1bP2Toggle state \x1bP1Confirm \x1bP0Return`,
  `\x1bPYIncrease  \x1bP3Decrease  \x1bPBConfirm`, `Hold then release \x1bPU`, combos `\x1bPT + \x1bPD + \x1bPU`,
  rapid-press `\x1bPW, \x1bPW, \x1bPW, \x1bPW`, actions `\x1bPLBlock`, `\x1bPMSwitch Weapon`, `\x1bPNDash`,
  `\x1bPOStrong Attack`, `\x1bPPFury`, `\x1bPQAttack`, `\x1bPRJump`, `\x1bPV (Gauge at Max)`.

## 2. How the game decodes the icon code (PPU disassembly)
* Text routines at PPU 0x257410, 0x2576F0, 0x257978, 0x257E50 (measure / wrap / layout; no calls) all decode:
  `icon = c - '0'` for digits, `c - 0x37` for letters (A=10 ... Z=35), `'_'` = 36. **37 icon slots, 0..36.**
* Icon widths: table pointer at TOC-0x1AD8 (TOC = 0x817E20) -> 0x69B4C8, two text sizes per icon:
  icons 0-A and D-Z = 24/28 px, **B and C = 36/40 px (wide)**, `_` = 12/14 px. Character widths: TOC-0x1AD4 -> 0x69B5F0.
* So a prompt is a **glyph index into a fixed 37-icon set**, chosen by the text, laid out by these routines and then
  drawn as a textured quad. Animation (movement, scale, alpha, pulsing) is applied to the text/sprite object, not to
  the glyph pixels.

## 3. Where a replacement can happen before rendering (both keep animation and timing)
* (a) Texture layer: replace the pixels of the icon atlas when the D3D12 backend uploads it (same size, same UV
  rectangles). Every draw, every transform and every timing stays the game's own. Needs: locate the atlas.
* (b) Code layer: the PPU text code is our recompiled C; the icon index can be remapped (for example per device) in
  the draw routine, and the width table at 0x69B4C8 can be patched in guest memory at run time for wider keyboard
  labels. The ELF file itself is never changed.

## 4. Not yet located / open
* The icon atlas texture: not among the 23 plain G1T files in the cache (95 textures decoded: effects, stage).
  It is in one of the 47 LZP2-compressed entries or in LINKDATA entries not cached in that session.
  Missing tool: an LZP2 decoder, or a texture dump at upload in the backend (both SAUD-buildable).
* The routine that emits the icon quad (UV lookup) is below the layout routines (callers 0x2644FC / 0x264540); not
  disassembled yet.
* Prompts that are not text: HUD sprites or layout files (20 `KSHL` entries) may carry button art outside `ESC P`;
  unknown until frames with those prompts are captured.
* 47 PAMF movies (6.4 GB): any button drawn inside a movie is baked into video pixels; not checked.
