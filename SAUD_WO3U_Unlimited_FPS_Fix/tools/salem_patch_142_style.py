import io, sys
p = "src/overlay.c"
s = io.open(p, encoding="utf-8", newline="").read()
NL = "\r\n" if "\r\n" in s else "\n"
def rep(old, new):
    global s
    old = old.replace("\n", NL); new = new.replace("\n", NL)
    if s.count(old) != 1: sys.exit("FAIL %d %r" % (s.count(old), old[:70]))
    s = s.replace(old, new)

rep('ov_arabic ? L"Times New Roman" : L"Palatino Linotype");', 'ov_arabic ? L"Times New Roman" : L"Georgia");')
rep("static void ov_star(OvPanel *p, int cx, int cy, int rad) {",
r'''// 1.4.2 native style: white italic serif with a dark outline and a soft violet glow, like the game's own menu text
static void ov_otext(HDC dc, const wchar_t *s, RECT r, int align_far, COLORREF c, int o) {
  RECT q = r; OffsetRect(&q, o, o + 1); ov_text(dc, s, q, align_far, RGB(60, 36, 140));
  for (int dy = -o; dy <= o; dy++) for (int dx = -o; dx <= o; dx++) if (dx || dy) { q = r; OffsetRect(&q, dx, dy); ov_text(dc, s, q, align_far, RGB(10, 6, 30)); }
  ov_text(dc, s, r, align_far, c);
}
static void ov_star(OvPanel *p, int cx, int cy, int rad) {''')
a = s.index("static void ov_render_menu(OvPanel *p, int fpx) {"); e = s.index("static void ov_render_counter(")
new = r'''static void ov_render_menu(OvPanel *p, int fpx) {   // 1.4.2: the game's own Options look: no card, glowing line, flare on the selected row
  memset(p->bits, 0, (size_t)p->w * p->h * 4);
  int W = p->w, H = p->h, row = fpx * 142 / 100, lx = fpx * 6 / 10, tx = fpx * 3 / 2;
  int ty = 0, th = fpx * 5 / 2, y0 = th + fpx * 6 / 10, o = fpx >= 28 ? 2 : 1;
  // very light dark veil behind the text (fades to the right) so the text stays readable on bright scenes
  ov_hgrad(p, 0, th, W * 85 / 100, y0 + 4 * row + fpx * 2, 14, 8, 34, 0.30, 0.0);
  // title swoosh: bright violet-white line under the title, fading to the right, with a soft glow
  for (int d = -5; d <= 5; d++) { double a = (d == 0 ? 0.95 : 0.30 * exp(-fabs((double)d) / 2.2)); ov_hgrad(p, 0, th - fpx / 5 + d, W * 9 / 10, th - fpx / 5 + d + 1, d == 0 ? 220 : 130, d == 0 ? 210 : 105, 255, a, 0.0); }
  // glowing vertical accent line on the left, tapering at both ends
  int ly0 = y0 - fpx / 3, ly1 = y0 + 4 * row + fpx / 3;
  for (int y = ly0; y < ly1; y++) {
    double t = fminf(1.0, fminf((double)(y - ly0), (double)(ly1 - y)) / (fpx * 0.9)); if (t < 0) t = 0;
    for (int d = -9; d <= 9; d++) { int core = d == 0 || d == 1;
      double a = (core ? 0.95 : 0.40 * exp(-fabs((double)d) / 3.0)) * t;
      ov_over(p, lx + d, y, core ? 214 : 140, core ? 204 : 112, 255, a); } }
  // selected row: soft horizontal purple-white flare with a bright core line, and the sparkle on the accent line
  if (ov_open) { int sy = y0 + ov_sel * row;
    for (int y = sy + row / 8; y < sy + row - row / 8; y++) { double v = 1 - fabs((y - (sy + row / 2.0)) / (row * 0.38)); if (v > 0) {
      ov_hgrad(p, lx, y, W * 96 / 100, y + 1, 138, 114, 255, 0.55 * v * v, 0.0);
      if (v > 0.82) ov_hgrad(p, lx, y, W * 80 / 100, y + 1, 230, 224, 255, 0.55 * (v - 0.82) / 0.18, 0.0); } }
    ov_star(p, lx + 1, sy + row / 2, fpx * 9 / 10); }
  size_t need = (size_t)W * H * 4; if (ov_snapcap < need) { free(ov_snap); ov_snap = (unsigned char *)malloc(need); ov_snapcap = ov_snap ? need : 0; }
  if (ov_snap) memcpy(ov_snap, p->bits, need);
  // text
  HDC dc = p->dc; SetBkMode(dc, TRANSPARENT);
  HFONT ft = ov_sfont(fpx * 21 / 10, FW_BOLD, 1), fbig = ov_sfont(fpx * 29 / 10, FW_BOLD, 1), fi = ov_sfont(fpx * 11 / 10, FW_BOLD, 1), fsel = ov_sfont(fpx * 12 / 10, FW_BOLD, 1),
        fs = ov_sfont(fpx * 6 / 10, FW_SEMIBOLD, 1), old = (HFONT)SelectObject(dc, ft);
  { const wchar_t *tt = T(L"Frame Rate", L"معدّل الإطارات");
    if (ov_arabic) ov_otext(dc, tt, ov_mr(p, tx - fpx / 2, ty, W - fpx, th), 0, RGB(250, 248, 255), o);
    else { SIZE sz; SelectObject(dc, fbig); GetTextExtentPoint32W(dc, tt, 1, &sz);   // big first letter, like the game's "Options"
      RECT r1 = {tx - fpx / 2, ty - fpx / 6, tx - fpx / 2 + sz.cx + fpx, th}; ov_otext(dc, L"F", r1, 0, RGB(250, 248, 255), o);
      SelectObject(dc, ft); RECT r2 = {tx - fpx / 2 + sz.cx - fpx / 10, ty + fpx / 8, W, th}; ov_otext(dc, tt + 1, r2, 0, RGB(250, 248, 255), o); } }
  wchar_t v[64], w2[96];
  for (int i = 0; i < 4; i++) {
    int ry = y0 + i * row, sel = ov_open && ov_sel == i;
    RECT tr = ov_mr(p, tx, ry, W - fpx * 6 / 10, ry + row);
    SelectObject(dc, sel ? fsel : fi);
    COLORREF tc = sel ? RGB(255, 255, 255) : RGB(206, 204, 240);
    if (i == 0) ov_otext(dc, T(L"FPS Limit", L"حدّ الإطارات"), tr, 0, tc, o);
    if (i == 1) ov_otext(dc, T(L"VSync", L"المزامنة العمودية"), tr, 0, tc, o);
    if (i == 2) ov_otext(dc, T(L"FPS Counter", L"عدّاد الإطارات"), tr, 0, tc, o);
    if (i == 3) ov_otext(dc, ov_auto ? T(L"Back to Options", L"العودة إلى الخيارات") : T(L"Close", L"إغلاق"), tr, 0, tc, o);
    v[0] = 0;
    if (i == 0) ov_fps_name(cfg_fps, v, 64);
    if (i == 1) wcscpy_s(v, 64, cfg_vsync ? T(L"On", L"تشغيل") : T(L"Off", L"إيقاف"));
    if (i == 2) wcscpy_s(v, 64, cfg_counter ? T(L"Shown", L"ظاهر") : T(L"Hidden", L"مخفي"));
    if (v[0]) { if (sel) swprintf_s(w2, 96, L"\u25C2  %ls  \u25B8", v); else wcscpy_s(w2, 96, v);
      ov_otext(dc, w2, tr, 1, sel ? RGB(255, 238, 178) : RGB(232, 214, 160), o); }
  }
  SelectObject(dc, fs);
  int ny = y0 + 4 * row + fpx / 3;
  RECT n2 = ov_mr(p, tx, ny, W - fpx / 2, ny + fpx * 9 / 10);
  if ((cfg_fps > 60 || cfg_fps == 0) && !ip_on) ov_otext(dc, T(L"Restart the game to apply", L"أعد تشغيل اللعبة للتطبيق"), n2, 0, RGB(255, 206, 130), 1);
  else if (cfg_fps > 120 || cfg_fps == 0) ov_otext(dc, T(L"VSync is off above 120 FPS", L"المزامنة العمودية متوقفة فوق 120"), n2, 0, RGB(206, 204, 240), 1);
  else if (cfg_fps > 60) ov_otext(dc, T(L"Generated in-between frames", L"إطارات وسيطة مولَّدة"), n2, 0, RGB(206, 204, 240), 1);
  else ov_otext(dc, T(L"Native frames, normal game speed", L"إطارات أصلية بسرعة اللعبة"), n2, 0, RGB(206, 204, 240), 1);
  RECT fr = ov_mr(p, tx, ny + fpx * 9 / 10, W - fpx / 2, ny + fpx * 18 / 10);
  ov_otext(dc, ov_open ? T(L"\u2195 Select   \u2194 Change   B / Esc  Back", L"\u2195 اختيار   \u2194 تغيير   B / Esc  رجوع")
                       : T(L"L3+R3 / F10   Change these settings", L"L3+R3 / F10   لتغيير هذه الإعدادات"), fr, 0, RGB(206, 204, 240), 1);
  SelectObject(dc, old); DeleteObject(ft); DeleteObject(fbig); DeleteObject(fi); DeleteObject(fsel); DeleteObject(fs);
  GdiFlush();
  // text pixels (changed by GDI) become opaque; everything else keeps the drawn alpha
  if (ov_snap) for (size_t i = 0; i < (size_t)W * H; i++) { unsigned char *d = p->bits + i * 4, *s0 = ov_snap + i * 4;
    if (d[0] != s0[0] || d[1] != s0[1] || d[2] != s0[2]) d[3] = 255; else d[3] = s0[3]; }
}
'''
if NL == "\r\n": new = new.replace("\n", "\r\n")
s = s[:a] + new + s[e:]
rep("int fpx = (int)d.Height / 56; if (fpx < 14) fpx = 14;", "int fpx = (int)d.Height / 30; if (fpx < 14) fpx = 14;")
rep("ov_panel(dev, &ov_pm, fpx * 34, fpx * 39 / 5)", "ov_panel(dev, &ov_pm, fpx * 17, fpx * 112 / 10)")
rep('''if (vis) {   // 1.4.1: bottom of the screen, below the game's list and above its button bar, inside 5% side / 15% bottom margins
          int pxx = (int)d.Width * 5 / 100, pyy = (int)d.Height * 85 / 100 - ov_pm.h;
          if (pxx + ov_pm.w > (int)d.Width * 95 / 100) pxx = (int)d.Width * 95 / 100 - ov_pm.w;
          if (pxx < (int)d.Width * 2 / 100) pxx = (int)d.Width * 2 / 100;
          if (pyy < 0) pyy = 0;''', '''if (vis) {   // 1.4.2: right of the game's list, inside 6% side margins and clear of the bottom button bar
          int pxx = (int)d.Width * 94 / 100 - ov_pm.w, pyy = (int)d.Height * 24 / 100;
          if (pxx < (int)d.Width * 45 / 100) pxx = (int)d.Width * 45 / 100;
          if (pyy + ov_pm.h > (int)d.Height * 86 / 100) pyy = (int)d.Height * 86 / 100 - ov_pm.h;
          if (pyy < 0) pyy = 0;''')
io.open(p, "w", encoding="utf-8", newline="").write(s); print("overlay patched")
t = io.open("src/saud_wo3u.c", encoding="utf-8", newline="").read()
assert t.count('#define SAUD_VERSION "1.4.2"') == 1
