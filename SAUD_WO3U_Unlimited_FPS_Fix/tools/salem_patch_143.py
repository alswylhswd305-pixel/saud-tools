import io, sys
def patch(path, pairs):
    s = io.open(path, encoding="utf-8", newline="").read()
    NL = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old = old.replace("\n", NL); new = new.replace("\n", NL)
        c = s.count(old)
        if c != 1: sys.exit("FAIL %s: %d matches for %r" % (path, c, old[:90]))
        s = s.replace(old, new)
    io.open(path, "w", encoding="utf-8", newline="").write(s); print("patched", path)

patch("src/interp11.c", [
# cache globals
("static unsigned char *ip_blendbuf; static size_t ip_blendcap;\n",
 """static unsigned char *ip_blendbuf; static size_t ip_blendcap;
// 1.4.3: pairing of each upload with the previous frame's upload (and the whole-upload jump test) depends only on the two
// real frames, not on the in-between time t. It is worked out once per game frame (first in-between frame) and reused
// for the next ones; the result is identical, the hashing / candidate search / jump scan is not repeated.
typedef struct { unsigned int po; unsigned char jump; } IpMc;
static IpMc *ip_mc; static size_t ip_mccap; static int ip_cache_fill = 1, ip_cache_cut;
"""),
# start of replay
("""  ip_keybuf = (unsigned long long *)ip_grow(ip_keybuf, &ip_keycap, f->ncmd + 1, 8); if (ip_overflow) return;
  ip_keys(f, ip_keybuf);
  if (ip_is_cut(f, pf, ip_keybuf)) { pf = NULL; InterlockedIncrement(&ip_stat_cuts); }   // cut / snap: in-between = frame N
  for (size_t j = 0; j < ip_npv; j++) ip_pv[j].used = 0;
""", """  if (ip_cache_fill) {
    ip_keybuf = (unsigned long long *)ip_grow(ip_keybuf, &ip_keycap, f->ncmd + 1, 8); if (ip_overflow) return;
    ip_mc = (IpMc *)ip_grow(ip_mc, &ip_mccap, f->ncmd + 1, sizeof(IpMc)); if (ip_overflow) return;
    ip_keys(f, ip_keybuf);
    ip_cache_cut = 0;
    if (ip_is_cut(f, pf, ip_keybuf)) { pf = NULL; ip_cache_cut = 1; InterlockedIncrement(&ip_stat_cuts); }   // cut / snap: in-between = frame N
    for (size_t j = 0; j < ip_npv; j++) ip_pv[j].used = 0;
  } else if (ip_cache_cut) pf = NULL;
"""),
# match
("""      if (pf && (int)len >= lmin && (int)len <= lmax && !(ip_skipmask >> ip_lenclass(len) & 1) && !(ip_lenclass(len) == 3 && ip_n3 >= ip_skip_lo && ip_n3 < ip_skip_hi) && ip_find_prev_best(ip_keybuf[i], (const float *)xd, len, &po)) {
""", """      int have = 0;
      if (ip_cache_fill) {
        have = pf && (int)len >= lmin && (int)len <= lmax && !(ip_skipmask >> ip_lenclass(len) & 1) && !(ip_lenclass(len) == 3 && ip_n3 >= ip_skip_lo && ip_n3 < ip_skip_hi) && ip_find_prev_best(ip_keybuf[i], (const float *)xd, len, &po);
        ip_mc[i].po = have ? po : 0xFFFFFFFFu; ip_mc[i].jump = 0;
      } else if (pf && ip_mc[i].po != 0xFFFFFFFFu) { have = 1; po = ip_mc[i].po; }
      if (have) {
"""),
("""        if (whole) for (UINT w0 = 0; w0 < len / 4 && !anyjump; w0 += 16) { UINT w1 = w0 + 16 < len / 4 ? w0 + 16 : len / 4; anyjump = ip_block_jumps(a + w0, b + w0, w1 - w0); }
""", """        if (whole) {
          if (ip_cache_fill) { for (UINT w0 = 0; w0 < len / 4 && !anyjump; w0 += 16) { UINT w1 = w0 + 16 < len / 4 ? w0 + 16 : len / 4; anyjump = ip_block_jumps(a + w0, b + w0, w1 - w0); }
            ip_mc[i].jump = (unsigned char)anyjump; }
          else anyjump = ip_mc[i].jump;
        }
"""),
# restore: hash set instead of linear scan
("""  static ULONG_PTR seen[4096]; int ns = 0;
  for (size_t i = f->ncmd; i-- > 0;) {
    IpCmd *k = &f->cmd[i];
    if (k->slot != IPS_UPLOAD) continue;
    int q; for (q = 0; q < ns; q++) if (seen[q] == k->a[0]) break;
    if (q < ns) continue; if (ns < 4096) seen[ns++] = k->a[0];
""", """  static ULONG_PTR seen[8192]; static unsigned sgen[8192]; static unsigned cur_gen; int ns = 0;   // 1.4.3: O(1) "already restored" test
  cur_gen++; if (!cur_gen) { memset(sgen, 0, sizeof sgen); cur_gen = 1; }
  for (size_t i = f->ncmd; i-- > 0;) {
    IpCmd *k = &f->cmd[i];
    if (k->slot != IPS_UPLOAD) continue;
    unsigned hh = (unsigned)(((k->a[0] >> 4) * 2654435761u) >> 7) & 8191; int found = 0;
    while (sgen[hh] == cur_gen) { if (seen[hh] == k->a[0]) { found = 1; break; } hh = (hh + 1) & 8191; }
    if (found) continue; if (ns < 4096) { seen[hh] = k->a[0]; sgen[hh] = cur_gen; ns++; }
"""),
])

patch("src/interp11_present.c", [
# timers + controller
("static double ip_acc, ip_dt_ema = 16.67, ip_last_t; static int ip_nlim = 1, ip_nfail = 99, ip_good, ip_cool, ip_last_fps = -1, ip_n_want, ip_age;\n",
 """static double ip_acc, ip_dt_ema = 16.67, ip_last_t; static int ip_nlim = 99, ip_nfail = 99, ip_good, ip_bad, ip_cool, ip_last_fps = -1, ip_n_want, ip_n_used, ip_age;
static double ip_tm_rep, ip_tm_res, ip_tm_q, ip_tm_pnt, ip_tm_prs; static LONG ip_tm_n;   // work time per generated frame (spin waits excluded)
"""),
("""  if (dt > 30) dt = 30;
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
""", """  if (dt > 40) dt = 40;
  ip_dt_ema += (dt - ip_dt_ema) * 0.03;
  if (ip_cool > 0) ip_cool--;
  if (ip_nfail < 99 && ++ip_age > 300) { ip_nfail = 99; ip_age = 0; }   // allow another try after ~5 s
  // 1.4.3: micro-dips never change anything. Only a sustained slowdown (the smoothed game frame time above 22 ms, i.e.
  // below ~45 fps, for 2.5 s in a row) takes one generated frame away; it is tried again after ~5 s of a steady 60.
  if (ip_dt_ema > 22.0) ip_bad++; else ip_bad = 0;
  if (ip_bad >= 150 && ip_cool == 0 && ip_n_used > 1) {
    int cur = ip_nlim < ip_n_used ? ip_nlim : ip_n_used;
    ip_nfail = cur; ip_nlim = cur - 1; ip_cool = 120; ip_good = 0; ip_bad = 0; ip_age = 0; ip_dt_ema = 16.67;
    slog("in-between frames: game below 45 fps for 2.5 s -> at most %d generated frames per game frame", ip_nlim);
  } else if (ip_dt_ema < 17.3) {
    if (++ip_good > 180 && ip_n_want > ip_nlim && ip_nlim + 1 < ip_nfail) {
      ip_nlim++; ip_good = 0; ip_cool = 90; ip_dt_ema = 16.67; slog("in-between frames: trying %d generated frames per game frame", ip_nlim); }
  } else ip_good = 0;
"""),
("cfg_fps != ip_last_fps) { ip_last_fps = cfg_fps; ip_acc = 0; ip_nlim = 1; ip_nfail = 99; ip_good = 0; ip_cool = 0; }",
 "cfg_fps != ip_last_fps) { ip_last_fps = cfg_fps; ip_acc = 0; ip_nlim = 99; ip_nfail = 99; ip_good = 0; ip_bad = 0; ip_cool = 0; }"),
("  ip_n_want = n; if (n > ip_nlim) n = ip_nlim;\n  return n;", "  ip_n_want = n; if (n > ip_nlim) n = ip_nlim;\n  ip_n_used = n; return n;"),
# loop timing
("""          ip_replay(x, cur, prev, (float)k / (n + 1));                                 // in-between frame I_k
          ip_restore_buffers(x, cur);
""", """          { double tA = now_ms(); ip_cache_fill = (k == 1);
            ip_replay(x, cur, prev, (float)k / (n + 1));                               // in-between frame I_k
            double tB = now_ms(); ip_restore_buffers(x, cur); ip_cache_fill = 1; ip_tm_rep += tB - tA; ip_tm_res += now_ms() - tB; }
          double tq0 = now_ms();
"""),
("""          ov_paint(sc);                                                                // menu / counter on generated frames too
""", """          ip_tm_q += now_ms() - tq0; double tp0 = now_ms();
          ov_paint(sc);                                                                // menu / counter on generated frames too
          ip_tm_pnt += now_ms() - tp0;
"""),
("""          present(sc, isync, iflags);                                                  // show I_k
""", """          { double tr0 = now_ms(); present(sc, isync, iflags); ip_tm_prs += now_ms() - tr0; ip_tm_n++; }   // show I_k
"""),
])

patch("src/saud_wo3u.c", [
('#define SAUD_VERSION "1.4.2"', '#define SAUD_VERSION "1.4.3"'),
("""ip_stat_amb); ip_stat_amb = 0; ip_cost_ms = 0; ip_stat_blend = ip_stat_up = ip_stat_jump = 0; }
""", """ip_stat_amb); ip_stat_amb = 0; ip_cost_ms = 0; ip_stat_blend = ip_stat_up = ip_stat_jump = 0;
      { LONG tn = InterlockedExchange(&ip_tm_n, 0); if (tn > 0) slog("  work per generated frame (spin waits excluded): replay %.2f + buffer restore %.2f + safety check %.2f + overlay %.2f + present %.2f = %.2f ms | generated %.0f/s, at most %d per game frame (wanted %d)",
          ip_tm_rep / tn, ip_tm_res / tn, ip_tm_q / tn, ip_tm_pnt / tn, ip_tm_prs / tn, (ip_tm_rep + ip_tm_res + ip_tm_q + ip_tm_pnt + ip_tm_prs) / tn, tn * 1000.0 / (stats_secs_), ip_nlim, ip_n_want);
        ip_tm_rep = ip_tm_res = ip_tm_q = ip_tm_pnt = ip_tm_prs = 0; } }
"""),
])
