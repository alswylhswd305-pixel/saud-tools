// native_vsync.c -- 1.4.0: the game's own Graphics Settings "V-Sync" row offers 120 / 144 / 240 / Unlimited.
// That row is really the game's frame-rate row: value 0 = 60 fps, 1 = 30 fps (engine frame divisor 1 / 2).
// Runtime in-memory patch of WO3U.exe 1.0.0.1 (build stamp 0x630F13CC) only. Every patched byte range is first compared
// with the expected original bytes; on any mismatch nothing is patched. Nothing on disk (exe, LINKFILE, saves, registry
// format) is changed: the game still saves 0 / 1 for this row, the extended choice is saved in SAUD_WO3U.ini.
//
// Game code (RVAs, found in the decrypted image):
//   0x27B810 set_framerate(v): v 0 = 60, 1 = 30 (writes divisor to 0xBA5368); v >= 2 is ignored by the game
//   0x3DCF46 Graphics Settings Apply: call set_framerate(screen->row[2])   (row values at screen+0xA8, row 2 = +0xB0)
//   0x3DD36B Right on row 2: cmp edx,1 / jge -> highest value 1
//   0x3DF3B0 label(this, row, value): text id = table[row][value]; id <= 0x7F -> text lookup 0x270650(0xBD4788, id, 0),
//            else the empty string 0xAC03B8. Row 2 table 0xAD3A40 = {0x24 "60", 0x25 "30"}
//   0x3DDE15 the call that draws rows 0-4 (rsi = the Graphics Settings screen); 0x3DEA1D draws Advanced rows 5-10
//   0x3DF4E2 14 bytes of int3 padding: holds an absolute jump to nv_apply_c (the Apply call is pointed there)
// Row values used here: 0 = 60, 1 = 30 (the game's own), 2 = 120, 3 = 144, 4 = 240, 5 = Unlimited.

static const int k_nv_fps[6] = {60, 30, 120, 144, 240, 0};
static BYTE *nv_b; static int nv_state;   // 0 not tried, 1 patched, -1 off / not this build
static void *nv_screen; static ULONGLONG nv_last_draw; static int nv_init_val = -1;
static int nv_wide = -1; static unsigned char nv_lab[6][160];
typedef void *(*pf_nv_text)(void *, unsigned, unsigned);
typedef void (*pf_nv_set)(unsigned);
static const DWORD k_nv_rowtab[11] = {0xAD3A48, 0xAD3A18, 0xAD3A40, 0xAD39F8, 0xAD39F8, 0xAD3A08, 0xAD39E0, 0xAD39F0, 0xAD39F0, 0xAD39F0, 0xAD39D8};

static int nv_index(int fps) { for (int i = 0; i < 6; i++) if (k_nv_fps[i] == fps) return i; return 0; }
static void *nv_orig_label(unsigned row, int value) {   // the game's own label code, unchanged behaviour
  DWORD tab = row > 10 ? 0xAD39F8 : k_nv_rowtab[row];
  unsigned id = *(unsigned *)(nv_b + tab + (LONG_PTR)value * 4);
  if (id > 0x7F) return nv_b + 0xAC03B8;
  return ((pf_nv_text)(nv_b + 0x270650))(nv_b + 0xBD4788, id, 0);
}
// Build the extra labels from the game's own "60" text (same encoding and format; "60" replaced by the new number).
static void nv_make_labels(void) {
  const unsigned char *p = (const unsigned char *)nv_orig_label(2, 0);
  if (!p || !p[0]) { nv_wide = -2; return; }
  nv_wide = p[1] == 0;
  static const char *num[6] = {"60", "30", "120", "144", "240", NULL};
  for (int v = 2; v < 6; v++) {
    unsigned char *o = nv_lab[v]; size_t n = 0, cap = sizeof nv_lab[v] - 4; int done = 0;
    if (!num[v]) { const char *u = "Unlimited"; for (; *u && n < cap; u++) { o[n++] = (unsigned char)*u; if (nv_wide) o[n++] = 0; } }
    else if (nv_wide) {
      const unsigned short *s = (const unsigned short *)p;
      for (int i = 0; s[i] && n < cap; i++) {
        if (!done && s[i] == '6' && s[i + 1] == '0') { for (const char *d = num[v]; *d; d++) { o[n++] = (unsigned char)*d; o[n++] = 0; } i++; done = 1; }
        else { o[n++] = (unsigned char)(s[i] & 0xFF); o[n++] = (unsigned char)(s[i] >> 8); }
      }
      if (!done) { n = 0; for (const char *d = num[v]; *d; d++) { o[n++] = (unsigned char)*d; o[n++] = 0; } }
    } else {
      for (int i = 0; p[i] && n < cap; i++) {
        if (!done && p[i] == '6' && p[i + 1] == '0') { for (const char *d = num[v]; *d; d++) o[n++] = (unsigned char)*d; i++; done = 1; }
        else o[n++] = p[i];
      }
      if (!done) { n = 0; for (const char *d = num[v]; *d; d++) o[n++] = (unsigned char)*d; }
    }
    o[n] = o[n + 1] = o[n + 2] = o[n + 3] = 0;
  }
  slog("native menu: frame rate labels built from the game's own text (%s)", nv_wide ? "UTF-16" : "8-bit");
}
// label(): replaces the game's function at 0x3DF3B0 (entered through nv_label_stub, which passes rsi as 'screen').
void *nv_label_c(void *t, unsigned row, int value, void *screen) {
  (void)t;
  if (row != 2) return nv_orig_label(row, value);
  if (screen && _ReturnAddress() == (void *)(nv_b + 0x3DDE1A)) {   // the Graphics Settings draw: rsi is its screen
    ULONGLONG now = GetTickCount64();
    if (screen != nv_screen || now - nv_last_draw > 400) {          // screen just opened: show the mod's current rate
      int *rv = (int *)((BYTE *)screen + 0xB0), want = nv_index(cfg_fps);
      if (*rv == 0 && want >= 2) { *rv = want; value = want; }
      nv_init_val = *rv; nv_screen = screen;
      slog("native menu: Graphics Settings opened, frame rate row %d (mod %d fps)", *rv, cfg_fps);
    }
    nv_last_draw = now;
  }
  if (value < 2 || value > 5) return nv_orig_label(2, value);
  if (nv_wide == -1) nv_make_labels();
  if (nv_wide < 0) return nv_orig_label(2, 0);
  return nv_lab[value];
}
void *g_nv_label_c = (void *)nv_label_c;
__attribute__((naked)) void nv_label_stub(void) { __asm__ volatile("movq %rsi, %r9\n\tjmpq *g_nv_label_c(%rip)"); }

// Apply: replaces the call to set_framerate in the Graphics Settings Apply handler.
void nv_apply_c(unsigned v) {
  pf_nv_set set = (pf_nv_set)(nv_b + 0x27B810);
  if (v > 5) { set(v); return; }               // not ours: the game's behaviour
  set(v >= 2 ? 0 : v);                         // above 60 the game itself runs at 60 (in-between frames are added)
  if ((int)v != nv_init_val) {                 // the row was changed on this visit
    slog("native menu: Apply frame rate row %u -> %d fps", v, k_nv_fps[v]);
    ov_set_fps(k_nv_fps[v]); ov_dirty = 1;
  }
  nv_init_val = (int)v;
}

static int nv_match(DWORD rva, const char *hex) {
  const BYTE *p = nv_b + rva;
  for (size_t i = 0; hex[2 * i]; i++) { unsigned x; if (sscanf_s(hex + 2 * i, "%2x", &x) != 1 || p[i] != (BYTE)x) return 0; }
  return 1;
}
static int nv_write(DWORD rva, const void *src, size_t n) {
  DWORD op; BYTE *p = nv_b + rva;
  if (!VirtualProtect(p, n, PAGE_EXECUTE_READWRITE, &op)) return 0;
  memcpy(p, src, n); VirtualProtect(p, n, op, &op); FlushInstructionCache(GetCurrentProcess(), p, n); return 1;
}
static void nv_install(void) {
  nv_state = -1; nv_b = (BYTE *)g_exe;
  if (!ini_int("FrameRate", "NativeMenuRow", 1)) { slog("native menu: frame rate row extension off (NativeMenuRow=0)"); return; }
  __try {
    IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)(nv_b + ((IMAGE_DOS_HEADER *)nv_b)->e_lfanew);
    if (nt->FileHeader.TimeDateStamp != 0x630F13CC || nt->OptionalHeader.SizeOfImage < 0xC08000) { slog("native menu: other game build, row not extended"); return; }
    int ok = nv_match(0x3DD365, "8b93b000000083fa010f8d0cffffff")        // Right on row 2
          && nv_match(0x3DCF40, "8b8bb0000000e8c5e8e9ff")                // Apply: call set_framerate
          && nv_match(0x3DF3B0, "4c8d0d490cc2ff83fa0a776b4863c2")        // label()
          && nv_match(0x3DF4E2, "cccccccccccccccccccccccccccc")          // padding
          && nv_match(0x27B810, "83f902737b534883ec208bd9")              // set_framerate
          && nv_match(0xAD3A40, "2400000025000000");                     // row 2 text ids
    ok = ok && nv_match(0x3DDE15, "e896150000") && nv_match(0x3DEA1D, "e88e090000");   // the two label() calls
    if (!ok) { slog("native menu: game code differs from the expected bytes -- row not extended (nothing patched)"); return; }
    BYTE cave[14] = {0xFF, 0x25, 0, 0, 0, 0}; void *fa = (void *)nv_apply_c; memcpy(cave + 6, &fa, 8);
    BYTE lab[15] = {0xFF, 0x25, 0, 0, 0, 0}; void *fl = (void *)nv_label_stub; memcpy(lab + 6, &fl, 8); lab[14] = 0x90;
    LONG rel = (LONG)(0x3DF4E2 - (0x3DCF46 + 5)); BYTE call[5] = {0xE8}; memcpy(call + 1, &rel, 4);
    BYTE maxv = 5;
    if (nv_write(0x3DF4E2, cave, sizeof cave) && nv_write(0x3DF3B0, lab, sizeof lab) &&
        nv_write(0x3DCF46, call, sizeof call) && nv_write(0x3DD36D, &maxv, 1)) {
      nv_state = 1; slog("native menu: Graphics Settings frame rate row extended: 60 / 30 / 120 / 144 / 240 / Unlimited");
    } else slog("native menu: VirtualProtect failed -- row not extended");
  } __except (EXCEPTION_EXECUTE_HANDLER) { slog("native menu: FAULT %08lx while checking -- row not extended", GetExceptionCode()); }
}
static void nv_tick(void) { static LONG n; if (nv_state == 0 && ++n >= 120) nv_install(); }   // after start-up (game code unpacked)
