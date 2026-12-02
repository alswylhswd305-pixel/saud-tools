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

NL = "\r\n" if "\r\n" in io.open("src/overlay.c", encoding="utf-8", newline="").read() else "\n"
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

