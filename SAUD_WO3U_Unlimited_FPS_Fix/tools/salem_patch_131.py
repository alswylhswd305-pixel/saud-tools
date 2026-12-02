import io, sys
def patch(path, pairs):
    s = io.open(path, encoding="utf-8", newline="").read()
    for old, new in pairs:
        c = s.count(old)
        if c != 1: sys.exit("FAIL %s: %d matches for %r" % (path, c, old[:70]))
        s = s.replace(old, new)
    io.open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", path)
NL = "\r\n" if "\r\n" in io.open("src/saud_wo3u.c", encoding="utf-8", newline="").read() else "\n"
def L(t): return t.replace("\n", NL)

patch("src/saud_wo3u.c", [
 ('#define SAUD_VERSION "1.3.0"', '#define SAUD_VERSION "1.3.1"'),
 (L("static DWORD WINAPI h_XGetState(DWORD i, XINPUT_STATE *s) {\n  DWORD r = xin_read(i, s);\n"),
  L("""// Controller priority (1.3.1): moving the mouse while playing with a controller made the game's input fight (cursor
// hover / mouse look taking over from the pad). While the controller was used in the last ControllerPriorityMs, the
// game sees an idle mouse: DirectInput mouse reads are emptied and GetCursorPos keeps returning the last position.
// As soon as the controller is idle for that long, the mouse works normally again.
static int cfg_padprio = 1, cfg_padprio_ms = 1500;
static volatile ULONGLONG g_pad_last; static POINT g_cur_frozen; static volatile LONG g_cur_frozen_ok;
static int pad_recent(void) { ULONGLONG l = g_pad_last; return cfg_padprio && l && GetTickCount64() - l < (ULONGLONG)cfg_padprio_ms; }
static void pad_note(const XINPUT_STATE *s) {
  const XINPUT_GAMEPAD *g = &s->Gamepad;
  if (g->wButtons || g->bLeftTrigger > 30 || g->bRightTrigger > 30 || abs((int)g->sThumbLX) > 7849 || abs((int)g->sThumbLY) > 7849 ||
      abs((int)g->sThumbRX) > 8689 || abs((int)g->sThumbRY) > 8689) g_pad_last = GetTickCount64();
}
static BOOL (WINAPI *o_GetCursorPos)(LPPOINT);
static BOOL WINAPI h_GetCursorPos(LPPOINT p) {
  BOOL r = o_GetCursorPos ? o_GetCursorPos(p) : GetCursorPos(p);
  if (!r || !p) return r;
  if (pad_recent() && g_cur_frozen_ok) *p = g_cur_frozen;   // controller in use: the game's cursor stays put
  else { g_cur_frozen = *p; g_cur_frozen_ok = 1; }
  return r;
}
static DWORD WINAPI h_XGetState(DWORD i, XINPUT_STATE *s) {
  DWORD r = xin_read(i, s);
  if (r == ERROR_SUCCESS && s) pad_note(s);
""")),
 ('ini_int("Display", "MenuLanguage", 0);   // 0 auto (Windows language), 1 English, 2 Arabic',
  'ini_int("Display", "MenuLanguage", 1);   // 1 English (default), 0 Windows language, 2 Arabic'),
 (L('  cfg_ip = ini_int("FrameRate", "InBetweenFrames", 0);\n'),
  L('  cfg_padprio = ini_int("Input", "ControllerPriority", 1); cfg_padprio_ms = ini_int("Input", "ControllerPriorityMs", 1500);\n  if (cfg_padprio_ms < 100) cfg_padprio_ms = 100; if (cfg_padprio_ms > 10000) cfg_padprio_ms = 10000;\n  cfg_ip = ini_int("FrameRate", "InBetweenFrames", 0);\n')),
 (L('  o_DI8Create = iat_hook("DINPUT8.dll", "DirectInput8Create", 0, (void *)h_DI8Create);   // in-game menu: keyboard\n'),
  L('  o_DI8Create = iat_hook("DINPUT8.dll", "DirectInput8Create", 0, (void *)h_DI8Create);   // in-game menu: keyboard\n  if (cfg_padprio) o_GetCursorPos = iat_hook("USER32.dll", "GetCursorPos", 0, (void *)h_GetCursorPos);   // controller priority\n  slog("input: controller priority %d (%d ms), GetCursorPos hook %d", cfg_padprio, cfg_padprio_ms, !!o_GetCursorPos);\n')),
 # Present re-entrancy guard
 ("static HRESULT STDMETHODCALLTYPE h_Present(IDXGISwapChain *sc, UINT sync, UINT flags) {\n".replace("\n", NL),
  L("""static HRESULT h_Present_impl(IDXGISwapChain *sc, UINT sync, UINT flags);
// Re-entrancy guard (1.3.1): overlays that hook Present (Steam's gameoverlayrenderer64.dll, capture tools) may call the
// swap chain's Present again from inside their hook. A nested call goes straight to the original so the mod never
// records, generates or draws frames twice on top of an overlay's half-finished state.
static __declspec(thread) int t_in_present;
static HRESULT STDMETHODCALLTYPE h_Present(IDXGISwapChain *sc, UINT sync, UINT flags) {
  if (t_in_present) return o_Present(sc, sync, flags);
  t_in_present = 1; HRESULT hr = h_Present_impl(sc, sync, flags); t_in_present = 0; return hr;
}
static HRESULT h_Present_impl(IDXGISwapChain *sc, UINT sync, UINT flags) {
""")),
])

patch("src/overlay.c", [
 (L("""static HRESULT STDMETHODCALLTYPE h_DiGetState(void *d, DWORD n, void *p) {
  pf_di_state f = (pf_di_state)di_orig(d, 9); if (!f) return E_FAIL;
  HRESULT hr = f(d, n, p);
  if ((ov_open || ov_hold) && p && SUCCEEDED(hr)) memset(p, 0, n);
  return hr;
}
static HRESULT STDMETHODCALLTYPE h_DiGetData(void *d, DWORD sz, void *buf, DWORD *n, DWORD fl) {
  pf_di_data f = (pf_di_data)di_orig(d, 10); if (!f) return E_FAIL;
  HRESULT hr = f(d, sz, buf, n, fl);
  if ((ov_open || ov_hold) && n && SUCCEEDED(hr)) *n = 0;
  return hr;
}
static HRESULT STDMETHODCALLTYPE h_DiCreateDevice(void *di, REFGUID g, void **dev, void *o) {
  pf_di_create f = (pf_di_create)di_orig(di, 3); if (!f) return E_FAIL;
  HRESULT hr = f(di, g, dev, o);
"""), L("""// Mouse devices (controller priority, 1.3.1): known by GUID_SysMouse at creation, or by the mouse state size
// (DIMOUSESTATE 16 / DIMOUSESTATE2 20 bytes; keyboard is 256, joysticks 80 / 272).
static const GUID k_guid_sysmouse = {0x6F1D2B60, 0xD5A0, 0x11CF, {0xBF, 0xC7, 0x44, 0x45, 0x53, 0x54, 0x00, 0x00}};
#define DI_NMOUSE 8
static void *volatile di_mice[DI_NMOUSE];
static int di_is_mouse(void *d) { for (int i = 0; i < DI_NMOUSE; i++) if (di_mice[i] == d) return 1; return 0; }
static void di_mark_mouse(void *d) {
  if (di_is_mouse(d)) return;
  for (int i = 0; i < DI_NMOUSE; i++) if (!InterlockedCompareExchangePointer((void *volatile *)&di_mice[i], d, NULL)) { slog("input: mouse device %p", d); return; }
}
static HRESULT STDMETHODCALLTYPE h_DiGetState(void *d, DWORD n, void *p) {
  pf_di_state f = (pf_di_state)di_orig(d, 9); if (!f) return E_FAIL;
  HRESULT hr = f(d, n, p);
  if (p && SUCCEEDED(hr)) {
    if (n == 16 || n == 20) di_mark_mouse(d);
    if (ov_open || ov_hold) memset(p, 0, n);
    else if (pad_recent() && di_is_mouse(d)) memset(p, 0, n);   // controller in use: idle mouse
  }
  return hr;
}
static HRESULT STDMETHODCALLTYPE h_DiGetData(void *d, DWORD sz, void *buf, DWORD *n, DWORD fl) {
  pf_di_data f = (pf_di_data)di_orig(d, 10); if (!f) return E_FAIL;
  HRESULT hr = f(d, sz, buf, n, fl);
  if (n && SUCCEEDED(hr) && (ov_open || ov_hold || (pad_recent() && di_is_mouse(d)))) *n = 0;
  return hr;
}
static HRESULT STDMETHODCALLTYPE h_DiCreateDevice(void *di, REFGUID g, void **dev, void *o) {
  pf_di_create f = (pf_di_create)di_orig(di, 3); if (!f) return E_FAIL;
  HRESULT hr = f(di, g, dev, o);
  if (SUCCEEDED(hr) && dev && *dev && IsEqualGUID(g, &k_guid_sysmouse)) di_mark_mouse(*dev);
""")),
])
