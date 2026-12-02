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
("static IpMc *ip_mc; static size_t ip_mccap; static int ip_cache_fill = 1, ip_cache_cut;\n",
 """static IpMc *ip_mc; static size_t ip_mccap; static int ip_cache_fill = 1, ip_cache_cut;
// 1.4.4: constant buffers bound to a geometry stage (VS / GS / HS / DS) in this frame or in its start state. Only those
// carry motion (camera / world matrices, bone palettes). A buffer used by the pixel shader only (UV offsets, texture-atlas
// rectangles, UV scroll, material / fog / lighting values) is never blended: the in-between frame uses frame N's values,
// exactly what the game itself draws. Blending them could show an atlas rectangle or UV offset half way between two
// values, i.e. a sliced / smeared texture on generated frames only. [FrameRate] BlendPixelShaderConstants=1 = old behaviour.
#define IP_GS 8192
static ULONG_PTR ip_gs_k[IP_GS]; static unsigned ip_gs_g[IP_GS], ip_gs_gen = 1; static int ip_ps_noblend = -1; static LONG64 ip_stat_psonly;
static unsigned ip_gs_h(ULONG_PTR p) { return (unsigned)(((p >> 4) * 2654435761u) >> 7) & (IP_GS - 1); }
static void ip_gs_add(ULONG_PTR p) { if (!p) return; unsigned h = ip_gs_h(p);
  for (int n = 0; n < IP_GS && ip_gs_g[h] == ip_gs_gen; n++) { if (ip_gs_k[h] == p) return; h = (h + 1) & (IP_GS - 1); }
  if (ip_gs_g[h] != ip_gs_gen) { ip_gs_k[h] = p; ip_gs_g[h] = ip_gs_gen; } }
static int ip_gs_has(ULONG_PTR p) { unsigned h = ip_gs_h(p);
  for (int n = 0; n < IP_GS && ip_gs_g[h] == ip_gs_gen; n++) { if (ip_gs_k[h] == p) return 1; h = (h + 1) & (IP_GS - 1); } return 0; }
static void ip_gs_build(IpFrame *f) {
  if (!++ip_gs_gen) { memset(ip_gs_g, 0, sizeof ip_gs_g); ip_gs_gen = 1; }
  for (size_t i = 0; i < f->ncmd; i++) { IpCmd *k = &f->cmd[i];
    if ((k->slot == 7 || k->slot == 22 || k->slot == 62 || k->slot == 66) && k->xlen) {
      void **v = (void **)(f->x + k->xoff); for (UINT j = 0; j < (UINT)k->a[1] && j < 14; j++) ip_gs_add((ULONG_PTR)v[j]); } }
}
"""),
("""      if (ip_cache_fill) {
        have = pf && (int)len""",
 """      if (ip_cache_fill) {
        if (ip_ps_noblend < 0) ip_ps_noblend = !GetPrivateProfileIntA("FrameRate", "BlendPixelShaderConstants", 0, g_ini);
        int psonly = pf && ip_ps_noblend && (k->a[2] & D3D11_BIND_CONSTANT_BUFFER) && !ip_gs_has(k->a[0]);
        if (psonly) ip_stat_psonly++;
        have = !psonly && pf && (int)len"""),
])

patch("src/interp11_present.c", [
("""          { double tA = now_ms(); ip_cache_fill = (k == 1);
""", """          if (k == 1) { ip_gs_build(cur); for (int s = 0; s < 5; s++) if (s != 1) for (int j = 0; j < 14; j++) ip_gs_add((ULONG_PTR)ip_start.cb[s][j]); }   // 1.4.4
          { double tA = now_ms(); ip_cache_fill = (k == 1);
"""),
])

patch("src/saud_wo3u.c", [
('#define SAUD_VERSION "1.4.3"', '#define SAUD_VERSION "1.4.4"'),
# 1.4.4: in-between stats were printed only when on-screen pacing data existed (often never with VSync off / flip model)
("""    memset(g_rc_hist, 0, sizeof g_rc_hist); g_rc_n = 0;
    if (cfg_ip && ip_on) {""", """    memset(g_rc_hist, 0, sizeof g_rc_hist); g_rc_n = 0;
  }
  {
    if (cfg_ip && ip_on) {"""),
("ambiguous pairs kept %lld\",\n", "ambiguous pairs kept %lld, pixel-shader-only uploads kept %lld\",\n"),
("ip_stat_amb); ip_stat_amb = 0;", "ip_stat_amb, ip_stat_psonly); ip_stat_amb = 0; ip_stat_psonly = 0;"),
("tn * 1000.0 / (secs)", "tn / (secs)"),
])
