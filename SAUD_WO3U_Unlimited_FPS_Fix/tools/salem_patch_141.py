import io, sys
def patch(path, pairs):
    s = io.open(path, encoding="utf-8", newline="").read()
    NL = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old = old.replace("\n", NL); new = new.replace("\n", NL)
        c = s.count(old)
        if c != 1: sys.exit("FAIL %s: %d matches for %r" % (path, c, old[:80]))
        s = s.replace(old, new)
    io.open(path, "w", encoding="utf-8", newline="").write(s); print("patched", path)

patch("src/interp11.c", [
 ("static int ip_on, ip_ready, ip_rec = 1, ip_overflow;\n",
  """static int ip_on, ip_ready, ip_rec = 1, ip_overflow;
// 1.4.1: VSync is only honoured up to 120 fps. Above that (144 / 240 / unlimited) frames are presented with sync interval 0
// (tearing allowed), so the display refresh no longer caps the frame rate. Before the in-between engine is running the
// setting stays as chosen (no generated frames yet, so nothing is lost).
static int eff_vsync(void) { return cfg_vsync && !((cfg_fps > 120 || cfg_fps == 0) && ip_on); }
"""),
])
patch("src/interp11_present.c", [
 ("""static int ip_gen_count(void) {
  int target = cfg_fps == 0 ? 240 : cfg_fps, n = (target + 30) / 60 - 1;
  if (n < 1) n = 1; if (n > 3) n = 3;
  if (cfg_vsync) { int hz = g_fullscreen && g_mode_hz ? g_mode_hz : g_desktop_hz, cap = hz / 60 - 1; if (cap < 1) cap = 1; if (n > cap) n = cap; }
  return n;
}
""", """// 1.4.1: the target is a (fractional) number of frames shown per game frame: 120 -> 2, 144 -> 2.4 (2,2,3,2,3 ...),
// 240 -> 4, unlimited -> up to 8. VSync on (only up to 120 fps) never shows more than the display can. A time budget keeps
// the game itself at 60: if the game frame rate sinks below ~55, one generated frame less is allowed (and not tried again
// for a minute); when it holds 60 for a few seconds, one more is tried, up to the target.
static double ip_acc, ip_dt_ema = 16.67, ip_last_t; static int ip_nlim = 1, ip_nfail = 99, ip_good, ip_cool, ip_last_fps = -1, ip_n_want, ip_age;
static void ip_budget_tick(void) {
  double t = now_ms(), dt = ip_last_t ? t - ip_last_t : 16.67; ip_last_t = t;
  if (dt > 30) dt = 30;
  ip_dt_ema += (dt - ip_dt_ema) * 0.05;
  if (ip_cool > 0) ip_cool--;
  if (ip_nfail < 99 && ++ip_age > 3600) { ip_nfail = 99; ip_age = 0; }
  if (ip_dt_ema > 18.0 && ip_cool == 0 && ip_nlim > 1) {
    ip_nfail = ip_nlim; ip_nlim--; ip_cool = 90; ip_good = 0; ip_age = 0; ip_dt_ema = 16.67;
    slog("in-between frames: game frame rate fell below 55 -> at most %d generated frames per game frame", ip_nlim);
  } else if (ip_dt_ema < 17.3) {
    if (++ip_good > 180 && ip_n_want > ip_nlim && ip_nlim + 1 < ip_nfail) {
      ip_nlim++; ip_good = 0; ip_cool = 90; ip_dt_ema = 16.67; slog("in-between frames: trying %d generated frames per game frame", ip_nlim); }
  } else ip_good = 0;
}
static int ip_gen_count(void) {
  if (cfg_fps != ip_last_fps) { ip_last_fps = cfg_fps; ip_acc = 0; ip_nlim = 1; ip_nfail = 99; ip_good = 0; ip_cool = 0; }   // live change: start over
  double T = cfg_fps == 0 ? 8.0 : cfg_fps / 60.0;
  if (eff_vsync()) { int hz = g_fullscreen && g_mode_hz ? g_mode_hz : g_desktop_hz; double cap = hz / 60; if (cap < 2) cap = 2; if (T > cap) T = cap; }
  ip_acc += T + 1e-9; int tot = (int)ip_acc; ip_acc -= tot;
  int n = tot - 1; if (n < 1) n = 1; if (n > 7) n = 7;
  ip_n_want = n; if (n > ip_nlim) n = ip_nlim;
  return n;
}
"""),
 ("  ID3D11DeviceContext *x = g_cw.inner; HRESULT hr;\n  EnterCriticalSection(&ip_cs); ip_rec = 0;",
  "  ID3D11DeviceContext *x = g_cw.inner; HRESULT hr;\n  ip_budget_tick();\n  EnterCriticalSection(&ip_cs); ip_rec = 0;"),
 ("UINT isync = cfg_vsync ? 1 : 0, iflags = flags;", "UINT isync = eff_vsync() ? 1 : 0, iflags = flags;"),
 ("if (!cfg_vsync) { while (now_ms() < tnext) Sleep(0); tnext += spacing; }", "if (!eff_vsync()) { while (now_ms() < tnext) Sleep(0); tnext += spacing; }"),
 ("if (go && !cfg_vsync) while (now_ms() < tnext) Sleep(0);", "if (go && !eff_vsync()) while (now_ms() < tnext) Sleep(0);"),
])
patch("src/saud_wo3u.c", [
 ('#define SAUD_VERSION "1.4.0"', '#define SAUD_VERSION "1.4.1"'),
 ("if (!cfg_vsync) { sync2 = 0; if (g_tearing && !g_fullscreen) pflags |= DXGI_PRESENT_ALLOW_TEARING; }",
  "if (!eff_vsync()) { sync2 = 0; if (g_tearing && !g_fullscreen) pflags |= DXGI_PRESENT_ALLOW_TEARING; }"),
 ('cfg_cnt_pos = ini_int("Display", "FpsCounterPosition", 1);',
  'cfg_cnt_pos = ini_int("Display", "FpsCounterPosition", 1);\n  if (cfg_fps > 120 || cfg_fps == 0) cfg_vsync = 0;   // 1.4.1: above 120 fps VSync is off (no display-refresh ceiling)'),
])
patch("src/overlay.c", [
 ("""  slog("menu: frame rate limit %d", v); ov_save();
}""", """  slog("menu: frame rate limit %d", v);
  if ((v > 120 || v == 0) && cfg_vsync) { cfg_vsync = 0; slog("menu: VSync switched off (no display-refresh ceiling above 120 FPS)"); }
  ov_save();
}"""),
 ("""  } else if (ov_sel == 1) { cfg_vsync = !cfg_vsync;""", """  } else if (ov_sel == 1 && (cfg_fps > 120 || cfg_fps == 0)) { slog("menu: VSync stays off above 120 FPS"); }
  else if (ov_sel == 1) { cfg_vsync = !cfg_vsync;"""),
 ("int fpx = (int)d.Height / 26; if (fpx < 14) fpx = 14;", "int fpx = (int)d.Height / 56; if (fpx < 14) fpx = 14;"),
 ("ov_panel(dev, &ov_pm, fpx * 17, fpx * 21 / 2)", "ov_panel(dev, &ov_pm, fpx * 34, fpx * 39 / 5)"),
 ("""if (vis) ov_draw_panel(x, &ov_pm, (int)d.Width - ov_pm.w - (int)d.Width * 5 / 100, (int)d.Height * 7 / 100, d.Width, d.Height, 1.0f);   // right of the game's Options list""",
  """if (vis) {   // 1.4.1: bottom of the screen, below the game's list and above its button bar, inside 5% side / 15% bottom margins
          int pxx = (int)d.Width * 5 / 100, pyy = (int)d.Height * 85 / 100 - ov_pm.h;
          if (pxx + ov_pm.w > (int)d.Width * 95 / 100) pxx = (int)d.Width * 95 / 100 - ov_pm.w;
          if (pxx < (int)d.Width * 2 / 100) pxx = (int)d.Width * 2 / 100;
          if (pyy < 0) pyy = 0;
          ov_draw_panel(x, &ov_pm, pxx, pyy, d.Width, d.Height, 1.0f);
        }"""),
])
# new compact two-column panel
s = io.open("src/overlay.c", encoding="utf-8", newline="").read()
a = s.index("static void ov_render_menu(OvPanel *p, int fpx) {"); e = s.index("static void ov_render_counter(")
new = r'''static void ov_render_menu(OvPanel *p, int fpx) {   // 1.4.1: compact two-column panel for the bottom of the screen
  memset(p->bits, 0, (size_t)p->w * p->h * 4);
  int W = p->w, H = p->h, ban = fpx * 17 / 10, row = fpx * 14 / 10, lx = fpx * 6 / 10, tx = fpx * 3 / 2;
  int cw = (W - lx) / 2;
  // title banner: purple, fading out to the right like the game's "Options" banner; gold rule below it
  ov_hgrad(p, 0, 0, W * 9 / 10, ban, 72, 44, 150, 0.85, 0.0);
  ov_hgrad(p, 0, ban, W * 3 / 4, ban + 2, 214, 172, 86, 0.95, 0.0);
  // body: dark violet veil fading at the far edge
  int by0 = ban + 2, by1 = H - fpx * 8 / 5;
  ov_hgrad(p, 0, by0, W * 7 / 10, by1, 16, 10, 36, 0.62, 0.40); ov_hgrad(p, W * 7 / 10, by0, W, by1, 16, 10, 36, 0.40, 0.0);
  // glowing violet edge line
  for (int y = by0 + fpx / 3; y < by1 - fpx / 3; y++) for (int d = -8; d <= 8; d++) {
    int core = d == 0 || d == 1; double a = core ? 0.95 : 0.35 * exp(-fabs((double)d) / 2.5);
    ov_over(p, lx + d, y, core ? 196 : 140, core ? 182 : 110, 255, a); }
  int y0 = by0 + fpx / 3;
  // selected item: violet light streak + sparkle (only while the panel has the controller)
  if (ov_open) { int sx = lx + (ov_sel / 2) * cw, sy = y0 + (ov_sel % 2) * row;
    for (int y = sy + row / 6; y < sy + row - row / 6; y++) { double v = 1 - fabs((y - (sy + row / 2.0)) / (row / 3.0)); if (v > 0) ov_hgrad(p, sx, y, sx + cw * 9 / 10, y + 1, 128, 104, 255, 0.70 * v, 0.0); }
    ov_star(p, sx + 1, sy + row / 2, fpx * 2 / 3); }
  // footer hint strip
  ov_hgrad(p, 0, H - fpx * 6 / 5, W, H, 6, 4, 14, 0.80, 0.55);
  size_t need = (size_t)W * H * 4; if (ov_snapcap < need) { free(ov_snap); ov_snap = (unsigned char *)malloc(need); ov_snapcap = ov_snap ? need : 0; }
  if (ov_snap) memcpy(ov_snap, p->bits, need);
  // text
  HDC dc = p->dc; SetBkMode(dc, TRANSPARENT);
  HFONT ft = ov_sfont(fpx * 3 / 2, FW_BOLD, 1), fi = ov_sfont(fpx, FW_SEMIBOLD, 1), fsel = ov_sfont(fpx * 6 / 5, FW_BOLD, 1),
        fv = ov_sfont(fpx * 9 / 10, FW_SEMIBOLD, 0), fs = ov_sfont(fpx * 5 / 8, FW_NORMAL, 0), old = (HFONT)SelectObject(dc, ft);
  ov_stext(dc, T(L"Frame Rate", L"معدّل الإطارات"), ov_mr(p, tx - fpx / 2, 0, W - fpx, ban), 0, RGB(246, 242, 255), 2);
  SelectObject(dc, fs); ov_stext(dc, L"SAUD", ov_mr(p, tx, 0, W - fpx, ban), 1, RGB(222, 182, 96), 1);
  wchar_t v[64], w2[96];
  for (int i = 0; i < 4; i++) {
    int cx0 = lx + (i / 2) * cw, ry = y0 + (i % 2) * row, sel = ov_open && ov_sel == i;
    RECT tr = ov_mr(p, cx0 + fpx * 9 / 10, ry, cx0 + cw - fpx * 4 / 10, ry + row);
    SelectObject(dc, sel ? fsel : fi);
    COLORREF tc = sel ? RGB(255, 255, 255) : RGB(214, 210, 230);
    if (i == 0) ov_stext(dc, T(L"FPS Limit", L"حدّ الإطارات"), tr, 0, tc, 2);
    if (i == 1) ov_stext(dc, T(L"VSync", L"المزامنة العمودية"), tr, 0, tc, 2);
    if (i == 2) ov_stext(dc, T(L"FPS Counter", L"عدّاد الإطارات"), tr, 0, tc, 2);
    if (i == 3) ov_stext(dc, ov_auto ? T(L"Back to Options", L"العودة إلى الخيارات") : T(L"Close", L"إغلاق"), tr, 0, tc, 2);
    SelectObject(dc, fv); v[0] = 0;
    if (i == 0) ov_fps_name(cfg_fps, v, 64);
    if (i == 1) wcscpy_s(v, 64, cfg_vsync ? T(L"On", L"تشغيل") : T(L"Off", L"إيقاف"));
    if (i == 2) wcscpy_s(v, 64, cfg_counter ? T(L"Shown", L"ظاهر") : T(L"Hidden", L"مخفي"));
    if (v[0]) { if (sel) swprintf_s(w2, 96, L"\u25C2  %ls  \u25B8", v); else wcscpy_s(w2, 96, v);
      ov_stext(dc, w2, tr, 1, sel ? RGB(255, 214, 110) : RGB(222, 182, 96), 2); }
  }
  SelectObject(dc, fs);
  int ny = y0 + 2 * row + fpx / 4;
  RECT n2 = ov_mr(p, tx, ny, W - fpx, ny + fpx * 3 / 4);
  if ((cfg_fps > 60 || cfg_fps == 0) && !ip_on) ov_stext(dc, T(L"Restart the game to apply this frame rate.", L"أعد تشغيل اللعبة لتطبيق هذا المعدّل."), n2, 0, RGB(255, 196, 110), 1);
  else if (cfg_fps > 120 || cfg_fps == 0) ov_stext(dc, T(L"VSync is off above 120 FPS. Extra frames follow what your PC can render.", L"فوق 120: المزامنة العمودية متوقفة. الإطارات الإضافية تتبع قدرة جهازك."), n2, 0, RGB(186, 178, 214), 1);
  else if (cfg_fps > 60) ov_stext(dc, T(L"Generated in-between frames, counted separately from native frames.", L"إطارات وسيطة مولَّدة، تُحسَب منفصلة عن الأصلية."), n2, 0, RGB(186, 178, 214), 1);
  else ov_stext(dc, T(L"Native frames at normal game speed (60 is the game default).", L"إطارات أصلية بسرعة اللعبة الطبيعية (60 هو الافتراضي)."), n2, 0, RGB(186, 178, 214), 1);
  RECT fr = ov_mr(p, tx, H - fpx * 6 / 5, W - fpx / 2, H);
  ov_stext(dc, ov_open ? T(L"\u2195 Select    \u2194 Change    B / Esc  Back", L"\u2195 اختيار    \u2194 تغيير    B / Esc  رجوع")
                       : T(L"L3+R3 / F10   Change these settings", L"L3+R3 / F10   لتغيير هذه الإعدادات"), fr, 1, RGB(200, 196, 214), 1);
  SelectObject(dc, old); DeleteObject(ft); DeleteObject(fi); DeleteObject(fsel); DeleteObject(fv); DeleteObject(fs);
  GdiFlush();
  // text pixels (changed by GDI) become opaque; everything else keeps the drawn alpha
  if (ov_snap) for (size_t i = 0; i < (size_t)W * H; i++) { unsigned char *d = p->bits + i * 4, *s0 = ov_snap + i * 4;
    if (d[0] != s0[0] || d[1] != s0[1] || d[2] != s0[2]) d[3] = 255; else d[3] = s0[3]; }
}
'''
if "\r\n" in s: new = new.replace("\n", "\r\n")
s = s[:a] + new + s[e:]
io.open("src/overlay.c", "w", encoding="utf-8", newline="").write(s); print("render_menu replaced")
