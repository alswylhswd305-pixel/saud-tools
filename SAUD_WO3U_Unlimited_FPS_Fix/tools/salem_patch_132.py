import io, sys
def patch(path, pairs):
    s = io.open(path, encoding="utf-8", newline="").read()
    NL = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old = old.replace("\n", NL); new = new.replace("\n", NL)
        c = s.count(old)
        if c != 1: sys.exit("FAIL %s: %d matches for %r" % (path, c, old[:70]))
        s = s.replace(old, new)
    io.open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", path)

patch("src/saud_wo3u.c", [
 ('#define SAUD_VERSION "1.3.1"', '#define SAUD_VERSION "1.3.2"'),
 ('cfg_vsync = ini_int("Display", "VSync", 1); cfg_counter = ini_int("Display", "FpsCounter", 0);',
  'cfg_vsync = ini_int("Display", "VSync", 1); cfg_counter = ini_int("Display", "FpsCounter", 0); cfg_cnt_pos = ini_int("Display", "FpsCounterPosition", 1);'),
 ('static int cfg_vsync = 1, cfg_counter = 0;', 'static int cfg_vsync = 1, cfg_counter = 0, cfg_cnt_pos = 1;   // FPS counter: 1 top-right (default), 0 top-left'),
])

old_det_head = "static int ov_battle_ctx;\n"
patch("src/overlay.c", [
 ("static int ov_battle_ctx;\n", """// 1.3.2: an "Options session" instead of a cursor test. In 1.3.0 the panel needed [0xC07138] == 256 and
// [0xC07120] == 0, which is only true while the game's cursor is on the FIRST Options item (Display): moving the
// cursor down (Controls, Sound, Graphics Settings ...) hid the panel. The session now:
//   starts : the screen id changes to 72 (Options entered from the pause menu, a sub-page or the main menu), or the
//            1.3.0 entry pattern (256 / 0), or Confirm (A / Enter / left click) on the main menu while the id is the
//            stale 72 left behind by an earlier Options visit (cancelled if another screen id follows within 2 s)
//   stays  : on every Options row and on the Options sub-pages (Display, Graphics Settings, Controls, Sound ...)
//   ends   : title (0), playing (1), Gallery (30), pause menu (39), or Back (B / Esc / right click / Backspace)
//            pressed on the top-level Options list in the main menu (the id stays 72 there)
static int ov_sess, ov_prev484 = -1, ov_prev138 = -1, ov_prev120 = -1, ov_ok_prev, ov_bk_prev, ov_nlog;
static ULONGLONG ov_pending;   // tick of a tentative main-menu Confirm entry
static void ov_buttons(int *ok, int *back) {   // raw Confirm / Back state (keyboard, mouse, controller)
  int f = ov_game_has_focus(); *ok = *back = 0;
  if (f) {
    *ok = ((GetAsyncKeyState(VK_RETURN) | GetAsyncKeyState(VK_LBUTTON)) & 0x8000) != 0;
    *back = ((GetAsyncKeyState(VK_ESCAPE) | GetAsyncKeyState(VK_RBUTTON) | GetAsyncKeyState(VK_BACK)) & 0x8000) != 0;
  }
  XINPUT_STATE s; memset(&s, 0, sizeof s);
  if ((f || g_pad_on) && xin_read(0, &s) == ERROR_SUCCESS) {
    if (s.Gamepad.wButtons & XINPUT_GAMEPAD_A) *ok = 1;
    if (s.Gamepad.wButtons & XINPUT_GAMEPAD_B) *back = 1;
  }
}
"""),
 ("""  if (v484 == 39) ov_battle_ctx = 1; else if (v484 != 72) ov_battle_ctx = 0;
""", """  if ((v484 != ov_prev484 || v138 != ov_prev138 || v120 != ov_prev120) && ov_nlog < 2000) {
    ov_nlog++; slog("menu: screen id %d, flags %d %d", v484, v138, v120); }
  int okd, bkd; ov_buttons(&okd, &bkd);
  int free_in = !ov_open && !ov_hold;   // presses that belong to the SAUD panel are not the game's
  int ok_e = okd && !ov_ok_prev && free_in, bk_e = bkd && !ov_bk_prev && free_in; ov_ok_prev = okd; ov_bk_prev = bkd;
  ULONGLONG now = GetTickCount64();
  if (v484 == 0 || v484 == 1 || v484 == 30 || v484 == 39) { ov_sess = 0; ov_pending = 0; }
  else if (v484 == 72) {
    if (ov_prev484 != 72 || (v138 == 256 && v120 == 0)) { ov_sess = 1; ov_pending = 0; }
    else if (ov_sess && bk_e && !ov_pending) ov_sess = 0;               // Back on the main menu's Options list
    else if (!ov_sess && ok_e) { ov_sess = 1; ov_pending = now; }        // Confirm on the main menu (stale 72)
    if (ov_pending && now - ov_pending > 2000) ov_pending = 0;           // it was Options: keep the session
  } else if (ov_pending) { ov_sess = 0; ov_pending = 0; }               // Confirm led to another screen
  ov_prev484 = v484; ov_prev138 = v138; ov_prev120 = v120;
"""),
 ("""  int a = v484 == 72 && ((v138 == 256 && v120 == 0) || ov_battle_ctx);
""", """  int a = ov_sess;
"""),
 ("""        if (cfg_counter && !vis) ov_draw_panel(x, &ov_pc, (int)d.Height / 40, (int)d.Height * 7 / 100, d.Width, d.Height, 0.72f);   // below other tools' counters
""", """        if (cfg_counter && !vis) {   // 1.3.2: top-right corner by default, clear of the game's menu titles (top-left)
          int m = (int)d.Height / 80;
          if (cfg_cnt_pos == 0) ov_draw_panel(x, &ov_pc, (int)d.Height / 40, (int)d.Height * 7 / 100, d.Width, d.Height, 0.72f);
          else ov_draw_panel(x, &ov_pc, (int)d.Width - ov_pc.w - m, m, d.Width, d.Height, 0.72f);
        }
"""),
])
