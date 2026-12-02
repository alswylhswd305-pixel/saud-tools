// overlay.c -- the mod's in-game settings menu (frame rate, VSync, FPS counter) and the FPS counter, drawn over the
// game's own image. Opens with F10 (keyboard) or L3+R3 (both sticks pressed). Changes apply at once and are saved to
// SAUD_WO3U.ini automatically. While the menu is open the game receives no keyboard / controller input.
//
// Text is drawn with Windows GDI into a bitmap (so Arabic is shaped and laid out right-to-left by Windows itself),
// copied into a texture and drawn with a tiny shader pair compiled at start-up by the system's d3dcompiler_47.dll.
// The FPS counter always shows native (game-rendered) frames apart from generated in-between frames.

typedef HRESULT (WINAPI *pf_d3dcompile)(LPCVOID, SIZE_T, LPCSTR, const void *, void *, LPCSTR, LPCSTR, UINT, UINT, ID3DBlob **, ID3DBlob **);

// ---- settings ------------------------------------------------------------------------------------------------
static const int k_fps_opt[] = {30, 60, 120, 144, 240, 0};   // 0 = unlimited
#define OV_NFPS 6
// Above 60 the extra frames are generated in-between frames (the game itself stays at 60). The engine for them is
// installed when the game starts, so switching up from 30/60 takes effect after a restart.
static int ov_fps_ok(int v) { (void)v; return 1; }
static int ov_sel, ov_dirty = 1, ov_arabic, ov_broken, ov_ready;

static void ov_save(void) {
  char v[16];
  sprintf_s(v, sizeof v, "%d", cfg_fps); WritePrivateProfileStringA("FrameRate", "FrameRateLimit", v, g_ini);
  sprintf_s(v, sizeof v, "%d", cfg_vsync); WritePrivateProfileStringA("Display", "VSync", v, g_ini);
  sprintf_s(v, sizeof v, "%d", cfg_counter); WritePrivateProfileStringA("Display", "FpsCounter", v, g_ini);
}
static void ov_set_fps(int v) {
  if (!ov_fps_ok(v) || v == cfg_fps) return;
  int was = cfg_fps; cfg_fps = v;
  if (was == 30 && v != 30) *(volatile int *)((BYTE *)g_exe + 0xBA5368) = 1;   // back to the engine's normal rate
  slog("menu: frame rate limit %d", v);
  if ((v > 120 || v == 0) && cfg_vsync) { cfg_vsync = 0; slog("menu: VSync switched off (no display-refresh ceiling above 120 FPS)"); }
  ov_save();
}

// ---- input ---------------------------------------------------------------------------------------------------
static WORD ov_padprev; static int ov_keyprev[8];
static int ov_key_edge(int slot, int vk) { int d = (GetAsyncKeyState(vk) & 0x8000) != 0; int e = d && !ov_keyprev[slot]; ov_keyprev[slot] = d; return e; }
static int ov_game_has_focus(void) { DWORD p = 0; GetWindowThreadProcessId(GetForegroundWindow(), &p); return p == GetCurrentProcessId(); }
static void ov_change(int dir) {
  if (ov_sel == 0) {   // frame rate: step to the next unlocked option
    int i = 0; while (i < OV_NFPS && k_fps_opt[i] != cfg_fps) i++;
    for (int k = 1; k < OV_NFPS; k++) { int j = ((i + dir * k) % OV_NFPS + OV_NFPS) % OV_NFPS; if (ov_fps_ok(k_fps_opt[j])) { ov_set_fps(k_fps_opt[j]); break; } }
  } else if (ov_sel == 1 && (cfg_fps > 120 || cfg_fps == 0)) { slog("menu: VSync stays off above 120 FPS"); }
  else if (ov_sel == 1) { cfg_vsync = !cfg_vsync; slog("menu: VSync %s", cfg_vsync ? "on" : "off"); ov_save(); }
  else if (ov_sel == 2) { cfg_counter = !cfg_counter; slog("menu: FPS counter %s", cfg_counter ? "on" : "off"); ov_save(); }
  ov_dirty = 1;
}
static void ov_input(void) {
  int focus = ov_game_has_focus();
  int up = 0, down = 0, left = 0, right = 0, ok = 0, back = 0, toggle = 0;
  if (focus) {
    toggle |= ov_key_edge(0, VK_F10); if (toggle) slog("menu: F10 pressed");
    if (ov_open) { up |= ov_key_edge(1, VK_UP); down |= ov_key_edge(2, VK_DOWN); left |= ov_key_edge(3, VK_LEFT);
                   right |= ov_key_edge(4, VK_RIGHT); ok |= ov_key_edge(5, VK_RETURN); back |= ov_key_edge(6, VK_ESCAPE); }
  }
  XINPUT_STATE s; memset(&s, 0, sizeof s);
  if ((focus || g_pad_on) && xin_read(0, &s) == ERROR_SUCCESS) {   // controller only while the game is the window in front
    WORD b = s.Gamepad.wButtons;
    if (s.Gamepad.sThumbLY < -20000) b |= XINPUT_GAMEPAD_DPAD_DOWN;
    if (s.Gamepad.sThumbLX > 20000) b |= XINPUT_GAMEPAD_DPAD_RIGHT; else if (s.Gamepad.sThumbLX < -20000) b |= XINPUT_GAMEPAD_DPAD_LEFT;
    if (s.Gamepad.sThumbLY > 20000) b |= XINPUT_GAMEPAD_DPAD_UP;
    WORD e = b & ~ov_padprev; ov_padprev = b;
    const WORD l3r3 = XINPUT_GAMEPAD_LEFT_THUMB | XINPUT_GAMEPAD_RIGHT_THUMB;
    if ((b & l3r3) == l3r3 && (e & l3r3)) { toggle = 1; slog("menu: L3+R3 (controller buttons %04x, sticks %d %d, automation %d)", s.Gamepad.wButtons, s.Gamepad.sThumbLX, s.Gamepad.sThumbLY, (int)g_pad_on); }
    { static WORD lastlog; if (e && b != lastlog && ov_open) { slog("menu: controller input %04x (raw buttons %04x, LX %d LY %d)", b, s.Gamepad.wButtons, s.Gamepad.sThumbLX, s.Gamepad.sThumbLY); lastlog = b; } }
    if (ov_open) { up |= !!(e & XINPUT_GAMEPAD_DPAD_UP); down |= !!(e & XINPUT_GAMEPAD_DPAD_DOWN); left |= !!(e & XINPUT_GAMEPAD_DPAD_LEFT);
                   right |= !!(e & XINPUT_GAMEPAD_DPAD_RIGHT); ok |= !!(e & XINPUT_GAMEPAD_A); back |= !!(e & XINPUT_GAMEPAD_B); }
  }
  if (ov_hold) {   // the button that closed the panel is still down: the game sees it only after release
    int any = (GetAsyncKeyState(VK_ESCAPE) | GetAsyncKeyState(VK_RETURN) | GetAsyncKeyState(VK_F10)) & 0x8000;
    XINPUT_STATE h; memset(&h, 0, sizeof h); if (xin_read(0, &h) == ERROR_SUCCESS && h.Gamepad.wButtons) any = 1;
    if (!any) ov_hold = 0;
  }
  if (toggle) { ov_open = !ov_open; if (!ov_open) ov_hold = 1; ov_dirty = 1; slog("menu: %s", ov_open ? "opened" : "closed"); return; }
  if (!ov_open) return;
  if (up) { ov_sel = (ov_sel + 3) % 4; ov_dirty = 1; }
  if (down) { ov_sel = (ov_sel + 1) % 4; ov_dirty = 1; }
  if (left) ov_change(-1);
  if (right) ov_change(1);
  if (ok) { if (ov_sel == 3) { ov_open = 0; ov_hold = 1; ov_dirty = 1; slog("menu: closed"); } else ov_change(1); }
  if (back) { ov_open = 0; ov_hold = 1; ov_dirty = 1; slog("menu: closed"); }
}

// DirectInput 8 (the game's keyboard): while the menu is open the game reads an idle keyboard.
// The game creates several DirectInput objects (keyboard, mouse, controllers) and their function tables can differ;
// the Steam overlay, for one, wraps some of them. The original function is therefore remembered per table: calling one
// table's original with another table's object crashed inside the Steam overlay (fixed in 1.2.1).
#define DI_NVT 32
typedef struct { void **vt; void *orig[11]; } DiVt;
static DiVt di_vts[DI_NVT]; static volatile LONG di_nvt; static SRWLOCK di_lock = SRWLOCK_INIT;
static void *di_orig(void *obj, int slot) {
  void **vt = *(void ***)obj; LONG n = di_nvt;
  for (LONG i = 0; i < n; i++) if (di_vts[i].vt == vt) return di_vts[i].orig[slot];
  return NULL;
}
static void di_hook(void *obj, int slot, void *fn) {
  void **vt = *(void ***)obj; if (vt[slot] == fn) return;
  AcquireSRWLockExclusive(&di_lock);
  DiVt *e = NULL; for (LONG i = 0; i < di_nvt; i++) if (di_vts[i].vt == vt) e = &di_vts[i];
  if (!e && di_nvt < DI_NVT) { e = &di_vts[di_nvt]; memset(e, 0, sizeof *e); e->vt = vt; MemoryBarrier(); InterlockedIncrement(&di_nvt); }
  if (e && vt[slot] != fn) {
    e->orig[slot] = vt[slot]; MemoryBarrier();
    DWORD op; if (VirtualProtect(&vt[slot], 8, PAGE_READWRITE, &op)) { vt[slot] = fn; VirtualProtect(&vt[slot], 8, op, &op); }
  }
  ReleaseSRWLockExclusive(&di_lock);
}
typedef HRESULT (STDMETHODCALLTYPE *pf_di_state)(void *, DWORD, void *);
typedef HRESULT (STDMETHODCALLTYPE *pf_di_data)(void *, DWORD, void *, DWORD *, DWORD);
typedef HRESULT (STDMETHODCALLTYPE *pf_di_create)(void *, REFGUID, void **, void *);
static HRESULT (WINAPI *o_DI8Create)(HINSTANCE, DWORD, REFIID, void **, void *);
// Mouse devices (controller priority, 1.3.1): known by GUID_SysMouse at creation, or by the mouse state size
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
  if (SUCCEEDED(hr) && dev && *dev) { di_hook(*dev, 9, (void *)h_DiGetState); di_hook(*dev, 10, (void *)h_DiGetData); }
  return hr;
}
static HRESULT WINAPI h_DI8Create(HINSTANCE h, DWORD v, REFIID r, void **out, void *o) {
  HRESULT hr = o_DI8Create(h, v, r, out, o);
  if (SUCCEEDED(hr) && out && *out) di_hook(*out, 3, (void *)h_DiCreateDevice);
  return hr;
}

// ---- GPU resources -----------------------------------------------------------------------------------------------
static ID3D11VertexShader *ov_vs; static ID3D11PixelShader *ov_ps; static ID3D11Buffer *ov_cb; static ID3D11SamplerState *ov_smp;
static ID3D11BlendState *ov_bs; static ID3D11RasterizerState *ov_rs; static ID3D11DepthStencilState *ov_dss;
typedef struct { ID3D11Texture2D *tex; ID3D11ShaderResourceView *srv; int w, h; HDC dc; HBITMAP bmp, old; unsigned char *bits; } OvPanel;
static OvPanel ov_pm, ov_pc;
static IpState ov_st;
static const char k_ov_hlsl[] =
  "cbuffer C : register(b0) { float4 rc; float4 al; };\n"
  "Texture2D T : register(t0); SamplerState S : register(s0);\n"
  "struct V { float4 p : SV_Position; float2 uv : TEXCOORD0; };\n"
  "V vs(uint id : SV_VertexID) { float2 u = float2(id & 1, id >> 1); V o; o.p = float4(lerp(rc.x, rc.z, u.x), lerp(rc.y, rc.w, u.y), 0, 1); o.uv = u; return o; }\n"
  "float4 ps(V i) : SV_Target { float4 c = T.Sample(S, i.uv); return float4(c.rgb, c.a * al.x); }\n";
static int ov_init(ID3D11Device *dev) {
  if (ov_ready || ov_broken) return ov_ready;
  ov_broken = 1;   // until everything below succeeded
  HMODULE dc = LoadLibraryA("d3dcompiler_47.dll"); pf_d3dcompile comp = dc ? (pf_d3dcompile)GetProcAddress(dc, "D3DCompile") : NULL;
  if (!comp) { slog("menu: d3dcompiler_47.dll not available -- in-game menu disabled"); return 0; }
  ID3DBlob *bv = NULL, *bp = NULL, *err = NULL;
  if (FAILED(comp(k_ov_hlsl, sizeof k_ov_hlsl - 1, "saud_overlay", NULL, NULL, "vs", "vs_4_0", 0, 0, &bv, &err)) ||
      FAILED(comp(k_ov_hlsl, sizeof k_ov_hlsl - 1, "saud_overlay", NULL, NULL, "ps", "ps_4_0", 0, 0, &bp, &err))) {
    slog("menu: shader compile failed -- in-game menu disabled"); if (err) err->lpVtbl->Release(err); if (bv) bv->lpVtbl->Release(bv); return 0; }
  HRESULT h = dev->lpVtbl->CreateVertexShader(dev, bv->lpVtbl->GetBufferPointer(bv), bv->lpVtbl->GetBufferSize(bv), NULL, &ov_vs);
  if (SUCCEEDED(h)) h = dev->lpVtbl->CreatePixelShader(dev, bp->lpVtbl->GetBufferPointer(bp), bp->lpVtbl->GetBufferSize(bp), NULL, &ov_ps);
  bv->lpVtbl->Release(bv); bp->lpVtbl->Release(bp);
  D3D11_BUFFER_DESC cd = {32, D3D11_USAGE_DYNAMIC, D3D11_BIND_CONSTANT_BUFFER, D3D11_CPU_ACCESS_WRITE, 0, 0};
  if (SUCCEEDED(h)) h = dev->lpVtbl->CreateBuffer(dev, &cd, NULL, &ov_cb);
  D3D11_SAMPLER_DESC sd; memset(&sd, 0, sizeof sd); sd.Filter = D3D11_FILTER_MIN_MAG_MIP_LINEAR;
  sd.AddressU = sd.AddressV = sd.AddressW = D3D11_TEXTURE_ADDRESS_CLAMP; sd.MaxLOD = D3D11_FLOAT32_MAX; sd.ComparisonFunc = D3D11_COMPARISON_NEVER;
  if (SUCCEEDED(h)) h = dev->lpVtbl->CreateSamplerState(dev, &sd, &ov_smp);
  D3D11_BLEND_DESC bd; memset(&bd, 0, sizeof bd); bd.RenderTarget[0].BlendEnable = TRUE;
  bd.RenderTarget[0].SrcBlend = D3D11_BLEND_SRC_ALPHA; bd.RenderTarget[0].DestBlend = D3D11_BLEND_INV_SRC_ALPHA; bd.RenderTarget[0].BlendOp = D3D11_BLEND_OP_ADD;
  bd.RenderTarget[0].SrcBlendAlpha = D3D11_BLEND_ZERO; bd.RenderTarget[0].DestBlendAlpha = D3D11_BLEND_ONE; bd.RenderTarget[0].BlendOpAlpha = D3D11_BLEND_OP_ADD;
  bd.RenderTarget[0].RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_ALL;
  if (SUCCEEDED(h)) h = dev->lpVtbl->CreateBlendState(dev, &bd, &ov_bs);
  D3D11_RASTERIZER_DESC rd; memset(&rd, 0, sizeof rd); rd.FillMode = D3D11_FILL_SOLID; rd.CullMode = D3D11_CULL_NONE; rd.DepthClipEnable = TRUE;
  if (SUCCEEDED(h)) h = dev->lpVtbl->CreateRasterizerState(dev, &rd, &ov_rs);
  D3D11_DEPTH_STENCIL_DESC dd; memset(&dd, 0, sizeof dd); dd.DepthFunc = D3D11_COMPARISON_ALWAYS;
  if (SUCCEEDED(h)) h = dev->lpVtbl->CreateDepthStencilState(dev, &dd, &ov_dss);
  if (FAILED(h)) { slog("menu: GPU resources failed %08lx -- in-game menu disabled", h); return 0; }
  ov_broken = 0; ov_ready = 1;
  slog("menu: ready (F10 or L3+R3), language %s", ov_arabic ? "Arabic" : "English");
  return 1;
}
static void ov_panel_free(OvPanel *p) {
  RL(p->srv); RL(p->tex);
  if (p->dc) { SelectObject(p->dc, p->old); DeleteObject(p->bmp); DeleteDC(p->dc); }
  memset(p, 0, sizeof *p);
}
static int ov_panel(ID3D11Device *dev, OvPanel *p, int w, int h) {
  if (p->tex && p->w == w && p->h == h) return 1;
  ov_panel_free(p);
  BITMAPINFO bi; memset(&bi, 0, sizeof bi); bi.bmiHeader.biSize = sizeof bi.bmiHeader; bi.bmiHeader.biWidth = w; bi.bmiHeader.biHeight = -h;
  bi.bmiHeader.biPlanes = 1; bi.bmiHeader.biBitCount = 32; bi.bmiHeader.biCompression = BI_RGB;
  p->dc = CreateCompatibleDC(NULL); p->bmp = CreateDIBSection(p->dc, &bi, DIB_RGB_COLORS, (void **)&p->bits, NULL, 0);
  if (!p->bmp) { ov_panel_free(p); return 0; }
  p->old = (HBITMAP)SelectObject(p->dc, p->bmp);
  D3D11_TEXTURE2D_DESC td; memset(&td, 0, sizeof td); td.Width = w; td.Height = h; td.MipLevels = 1; td.ArraySize = 1;
  td.Format = DXGI_FORMAT_B8G8R8A8_UNORM; td.SampleDesc.Count = 1; td.Usage = D3D11_USAGE_DYNAMIC; td.BindFlags = D3D11_BIND_SHADER_RESOURCE; td.CPUAccessFlags = D3D11_CPU_ACCESS_WRITE;
  if (FAILED(dev->lpVtbl->CreateTexture2D(dev, &td, NULL, &p->tex)) ||
      FAILED(dev->lpVtbl->CreateShaderResourceView(dev, (ID3D11Resource *)p->tex, NULL, &p->srv))) { ov_panel_free(p); return 0; }
  p->w = w; p->h = h; return 1;
}
static void ov_upload(ID3D11DeviceContext *x, OvPanel *p) {
  GdiFlush();
  D3D11_MAPPED_SUBRESOURCE m;
  if (FAILED(x->lpVtbl->Map(x, (ID3D11Resource *)p->tex, 0, D3D11_MAP_WRITE_DISCARD, 0, &m))) return;
  for (int y = 0; y < p->h; y++) memcpy((unsigned char *)m.pData + (size_t)y * m.RowPitch, p->bits + (size_t)y * p->w * 4, (size_t)p->w * 4);
  x->lpVtbl->Unmap(x, (ID3D11Resource *)p->tex, 0);
}

// ---- text ----------------------------------------------------------------------------------------------------
static HFONT ov_font(int px, int weight) {
  return CreateFontW(-px, 0, 0, 0, weight, 0, 0, 0, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY, 0, L"Segoe UI");
}
static void ov_text(HDC dc, const wchar_t *s, RECT r, int align_far, COLORREF c) {
  // align_far 0 = reading start (left in English, right in Arabic), 1 = reading end
  UINT f = DT_SINGLELINE | DT_VCENTER | DT_NOPREFIX;
  int right = ov_arabic ? !align_far : align_far;
  f |= right ? DT_RIGHT : DT_LEFT; if (ov_arabic) f |= DT_RTLREADING;
  SetTextColor(dc, c); DrawTextW(dc, s, -1, &r, f);
}
static void ov_fill(HDC dc, RECT r, COLORREF c) { HBRUSH b = CreateSolidBrush(c); FillRect(dc, &r, b); DeleteObject(b); }
#define T(en, ar) (ov_arabic ? (ar) : (en))
static void ov_fps_name(int v, wchar_t *o, int n) {
  if (v == 0) swprintf_s(o, n, L"%ls", T(L"Unlimited", L"غير محدود"));
  else swprintf_s(o, n, L"%d FPS", v);
}
// ---- panel in the game's own Options style ---------------------------------------------------------------------
// Purple title banner fading to the right, thin gold rule, glowing violet edge line, italic serif items, a violet
// light streak with a sparkle on the selected row, gold values, dark hint strip. Mirrored for Arabic.
static unsigned char *ov_snap; static size_t ov_snapcap;
static void ov_over(OvPanel *p, int x, int y, int r, int g, int b, double a) {   // straight-alpha "over" into the DIB
  if (x < 0 || y < 0 || x >= p->w || y >= p->h || a <= 0) return;
  if (ov_arabic) x = p->w - 1 - x;
  unsigned char *d = p->bits + ((size_t)y * p->w + x) * 4; double da = d[3] / 255.0, oa = a + da * (1 - a); if (oa <= 0) return;
  d[0] = (unsigned char)((b * a + d[0] * da * (1 - a)) / oa); d[1] = (unsigned char)((g * a + d[1] * da * (1 - a)) / oa);
  d[2] = (unsigned char)((r * a + d[2] * da * (1 - a)) / oa); d[3] = (unsigned char)(oa * 255);
}
static void ov_hgrad(OvPanel *p, int x0, int y0, int x1, int y1, int r, int g, int b, double a0, double a1) {
  for (int y = y0; y < y1; y++) for (int x = x0; x < x1; x++) ov_over(p, x, y, r, g, b, a0 + (a1 - a0) * (x - x0) / (double)(x1 - x0 > 1 ? x1 - x0 : 1));
}
static RECT ov_mr(OvPanel *p, int l, int t, int r, int b) { RECT q = {l, t, r, b}; if (ov_arabic) { q.left = p->w - r; q.right = p->w - l; } return q; }
static HFONT ov_sfont(int px, int weight, int italic) {   // the game's menus use an italic serif
  return CreateFontW(-px, 0, 0, 0, weight, italic && !ov_arabic, 0, 0, DEFAULT_CHARSET, OUT_TT_PRECIS, CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY, 0,
                     ov_arabic ? L"Times New Roman" : L"Georgia");
}
static void ov_stext(HDC dc, const wchar_t *s, RECT r, int align_far, COLORREF c, int sh) {   // text with the game's soft shadow
  RECT r2 = r; OffsetRect(&r2, sh, sh); ov_text(dc, s, r2, align_far, RGB(8, 4, 20));
  ov_text(dc, s, r, align_far, c);
}
// 1.4.2 native style: white italic serif with a dark outline and a soft violet glow, like the game's own menu text
static void ov_otext(HDC dc, const wchar_t *s, RECT r, int align_far, COLORREF c, int o) {
  RECT q = r; OffsetRect(&q, o, o + 1); ov_text(dc, s, q, align_far, RGB(60, 36, 140));
  for (int dy = -o; dy <= o; dy++) for (int dx = -o; dx <= o; dx++) if (dx || dy) { q = r; OffsetRect(&q, dx, dy); ov_text(dc, s, q, align_far, RGB(10, 6, 30)); }
  ov_text(dc, s, r, align_far, c);
}
static void ov_star(OvPanel *p, int cx, int cy, int rad) {   // the sparkle at the selected row
  for (int d = -rad; d <= rad; d++) { double a = 1.0 - fabs((double)d) / rad;
    ov_over(p, cx + d, cy, 255, 255, 255, a); ov_over(p, cx, cy + d, 255, 255, 255, a);
    ov_over(p, cx + d / 2, cy + d / 2, 230, 220, 255, a * 0.5); ov_over(p, cx + d / 2, cy - d / 2, 230, 220, 255, a * 0.5); }
  for (int y = -rad / 2; y <= rad / 2; y++) for (int x = -rad / 2; x <= rad / 2; x++) { double r = sqrt((double)x * x + y * y) / (rad / 2.0); if (r < 1) ov_over(p, cx + x, cy + y, 190, 170, 255, 0.45 * (1 - r)); }
}
static int ov_auto, ov_auto_ok;   // panel shown next to the game's Options screen
static void ov_render_menu(OvPanel *p, int fpx) {   // 1.4.2: the game's own Options look: no card, glowing line, flare on the selected row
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
static void ov_render_counter(OvPanel *p, int fpx, double nat, double gen) {
  HDC dc = p->dc; RECT all = {0, 0, p->w, p->h}; ov_fill(dc, all, RGB(10, 12, 16)); SetBkMode(dc, TRANSPARENT);
  HFONT f = ov_font(fpx, FW_SEMIBOLD), old = (HFONT)SelectObject(dc, f);
  wchar_t s[96]; int pad = fpx / 2;
  RECT r1 = {pad, 0, p->w - pad, p->h / 2 + fpx / 8};
  swprintf_s(s, 96, ov_arabic ? L"أصلية: %.0f إطار/ث" : L"Native: %.0f FPS", nat); ov_text(dc, s, r1, 0, RGB(120, 230, 140));
  RECT r2 = {pad, p->h / 2 - fpx / 8, p->w - pad, p->h};
  if (gen > 0.5) swprintf_s(s, 96, ov_arabic ? L"مولَّدة: %.0f إطار/ث" : L"Generated: %.0f FPS", gen);
  else swprintf_s(s, 96, L"%ls", ov_arabic ? L"مولَّدة: لا يوجد" : L"Generated: none");
  ov_text(dc, s, r2, 0, RGB(150, 170, 230));
  SelectObject(dc, old); DeleteObject(f); GdiFlush();
  for (size_t i = 0; i < (size_t)p->w * p->h; i++) p->bits[i * 4 + 3] = 255;
}

// ---- per frame -------------------------------------------------------------------------------------------------
static void ov_draw_panel(ID3D11DeviceContext *x, OvPanel *p, int px, int py, UINT bw, UINT bh, float alpha) {
  D3D11_MAPPED_SUBRESOURCE m;
  if (FAILED(x->lpVtbl->Map(x, (ID3D11Resource *)ov_cb, 0, D3D11_MAP_WRITE_DISCARD, 0, &m))) return;
  float *c = (float *)m.pData;
  c[0] = px * 2.0f / bw - 1; c[1] = 1 - py * 2.0f / bh; c[2] = (px + p->w) * 2.0f / bw - 1; c[3] = 1 - (py + p->h) * 2.0f / bh;
  c[4] = alpha; c[5] = c[6] = c[7] = 0;
  x->lpVtbl->Unmap(x, (ID3D11Resource *)ov_cb, 0);
  x->lpVtbl->PSSetShaderResources(x, 0, 1, &p->srv);
  x->lpVtbl->Draw(x, 4, 0);
}
static double ov_t0, ov_nat, ov_gen; static LONG ov_np, ov_g0; static int ov_cnt_dirty = 1;
// Is the game's own Options screen open? Found by comparing the game's memory on its screens (WO3U.exe 1.0.0.1, build
// stamp 0x630F13CC only; any other build leaves the panel to F10 / L3+R3):
//   main menu Options : screen id [0xC07484] == 72 and sub-menu flags [0xC07138] == 256, [0xC07120] == 0
//   in-battle Options : screen id 72 after the pause menu (screen id 39) was seen
// 1.3.2: an "Options session" instead of a cursor test. In 1.3.0 the panel needed [0xC07138] == 256 and
// [0xC07120] == 0, which is only true while the game's cursor is on the FIRST Options item (Display): moving the
// cursor down (Controls, Sound, Graphics Settings ...) hid the panel. The session now:
//   starts : the screen id changes to 72 (Options entered from the pause menu, a sub-page or the main menu), or the
//            1.3.0 entry pattern (256 / 0), or Confirm (A / Enter / left click) on the main menu while the id is the
//            stale 72 left behind by an earlier Options visit (cancelled if another screen id follows within 2 s)
//   stays  : on every Options row and on the Options sub-pages; entering screen 29 (Display / Graphics Settings)
//            also opens or keeps the panel (1.3.3)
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
static void ov_detect(void) {
  if (ov_auto_ok < 0) return;
  if (ov_auto_ok == 0) {
    BYTE *b = (BYTE *)g_exe; IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)(b + ((IMAGE_DOS_HEADER *)b)->e_lfanew);
    ov_auto_ok = nt->FileHeader.TimeDateStamp == 0x630F13CC && nt->OptionalHeader.SizeOfImage > 0xC08000 && ini_int("Display", "AutoOpenInOptions", 0) ? 1 : -1;
    slog("menu: panel beside the game's Options screen %s", ov_auto_ok > 0 ? "enabled" : "off (F10 / L3+R3 still open it)");
    if (ov_auto_ok < 0) return;
  }
  BYTE *b = (BYTE *)g_exe;
  int v484 = *(volatile int *)(b + 0xC07484), v138 = *(volatile int *)(b + 0xC07138), v120 = *(volatile int *)(b + 0xC07120);
  if ((v484 != ov_prev484 || v138 != ov_prev138 || v120 != ov_prev120) && ov_nlog < 2000) {
    ov_nlog++; slog("menu: screen id %d, flags %d %d", v484, v138, v120); }
  int okd, bkd; ov_buttons(&okd, &bkd);
  int free_in = !ov_open && !ov_hold;   // presses that belong to the SAUD panel are not the game's
  int ok_e = okd && !ov_ok_prev && free_in, bk_e = bkd && !ov_bk_prev && free_in; ov_ok_prev = okd; ov_bk_prev = bkd;
  ULONGLONG now = GetTickCount64();
  if (v484 == 0 || v484 == 1 || v484 == 30 || v484 == 39) { ov_sess = 0; ov_pending = 0; }  // title, play, Gallery, pause
  else if (v484 == 29) { ov_sess = 1; ov_pending = 0; }  // Display / Graphics Settings: open or keep the panel
  else if (v484 == 72) {
    if (ov_prev484 != 72 || (v138 == 256 && v120 == 0)) { ov_sess = 1; ov_pending = 0; }
    else if (ov_sess && bk_e && !ov_pending) ov_sess = 0;               // Back on the main menu's Options list
    else if (!ov_sess && ok_e) { ov_sess = 1; ov_pending = now; }        // Confirm on the main menu (stale 72)
    if (ov_pending && now - ov_pending > 2000) ov_pending = 0;           // it was Options: keep the session
  } else if (ov_pending) { ov_sess = 0; ov_pending = 0; }               // Confirm led to another screen
  ov_prev484 = v484; ov_prev138 = v138; ov_prev120 = v120;
  // [0xC07484] is the current screen id: 72 Options (top level, main menu and battle), 29 Display page, 30 Gallery,
  // 39 pause menu, 1 playing, 0 title. It keeps 72 after Options closes to the main menu, where the sub-menu flag
  // [0xC07138] drops back to 32; in battle the pause menu (39) is seen first.
  int a = ov_sess;
  if (a != ov_auto) { ov_auto = a; ov_dirty = 1; if (!a) ov_open = 0; slog("menu: game Options screen %s", a ? "open -- panel shown" : "closed"); }
}
static void ov_frame(IDXGISwapChain *sc) {
  if (ov_broken) return;
  // native frame rate for the counter (generated frames are counted apart)
  { double t = now_ms(); ov_np++; if (!ov_t0) { ov_t0 = t; ov_g0 = g_gen_total; }
    if (t - ov_t0 >= 500) { ov_nat = ov_np * 1000.0 / (t - ov_t0); LONG g = g_gen_total; ov_gen = (g - ov_g0) * 1000.0 / (t - ov_t0); ov_g0 = g; ov_np = 0; ov_t0 = t; ov_cnt_dirty = 1; } }
  ov_detect();
  ov_input();
  ov_paint(sc);
}
// draw the menu / counter onto the current back buffer (game frames and generated frames)
static void ov_paint(IDXGISwapChain *sc) {
  if (ov_broken || (!ov_open && !ov_auto && !cfg_counter)) return;
  __try {
    ID3D11Texture2D *bb = NULL; ID3D11Device *dev = NULL; ID3D11DeviceContext *x = NULL; ID3D11RenderTargetView *rtv = NULL;
    if (FAILED(sc->lpVtbl->GetBuffer(sc, 0, &IID_ID3D11Texture2D, (void **)&bb)) || !bb) return;
    bb->lpVtbl->GetDevice(bb, &dev);
    if (g_cw.inner) { x = g_cw.inner; x->lpVtbl->AddRef(x); } else dev->lpVtbl->GetImmediateContext(dev, &x);
    if (ov_init(dev)) {
      D3D11_TEXTURE2D_DESC d; bb->lpVtbl->GetDesc(bb, &d);
      int fpx = (int)d.Height / 30; if (fpx < 14) fpx = 14; int vis = ov_open || ov_auto;
      int cpx = (int)d.Height / 48; if (cpx < 12) cpx = 12;
      int okm = !vis || ov_panel(dev, &ov_pm, fpx * 17, fpx * 112 / 10);
      int okc = !cfg_counter || ov_panel(dev, &ov_pc, cpx * 13, cpx * 3);
      HRESULT hr = o_CreateRTV ? o_CreateRTV(dev, (ID3D11Resource *)bb, NULL, &rtv) : dev->lpVtbl->CreateRenderTargetView(dev, (ID3D11Resource *)bb, NULL, &rtv);
      if (okm && okc && SUCCEEDED(hr) && rtv) {
        if (vis && ov_dirty) { ov_render_menu(&ov_pm, fpx); ov_upload(x, &ov_pm); ov_dirty = 0; }
        if (cfg_counter && ov_cnt_dirty) { ov_render_counter(&ov_pc, cpx, ov_nat, ov_gen); ov_upload(x, &ov_pc); ov_cnt_dirty = 0; }
        st_save(x, &ov_st);
        D3D11_VIEWPORT vp = {0, 0, (float)d.Width, (float)d.Height, 0, 1};
        x->lpVtbl->OMSetRenderTargets(x, 1, &rtv, NULL); x->lpVtbl->RSSetViewports(x, 1, &vp); x->lpVtbl->RSSetState(x, ov_rs);
        x->lpVtbl->OMSetBlendState(x, ov_bs, NULL, 0xFFFFFFFF); x->lpVtbl->OMSetDepthStencilState(x, ov_dss, 0);
        x->lpVtbl->IASetInputLayout(x, NULL); x->lpVtbl->IASetPrimitiveTopology(x, D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP);
        x->lpVtbl->VSSetShader(x, ov_vs, NULL, 0); x->lpVtbl->PSSetShader(x, ov_ps, NULL, 0);
        x->lpVtbl->GSSetShader(x, NULL, NULL, 0); x->lpVtbl->HSSetShader(x, NULL, NULL, 0); x->lpVtbl->DSSetShader(x, NULL, NULL, 0);
        x->lpVtbl->VSSetConstantBuffers(x, 0, 1, &ov_cb); x->lpVtbl->PSSetConstantBuffers(x, 0, 1, &ov_cb); x->lpVtbl->PSSetSamplers(x, 0, 1, &ov_smp);
        x->lpVtbl->SetPredication(x, NULL, FALSE);
        if (cfg_counter && !vis) {   // 1.3.2: top-right corner by default, clear of the game's menu titles (top-left)
          int m = (int)d.Height / 80;
          if (cfg_cnt_pos == 0) ov_draw_panel(x, &ov_pc, (int)d.Height / 40, (int)d.Height * 7 / 100, d.Width, d.Height, 0.72f);
          else ov_draw_panel(x, &ov_pc, (int)d.Width - ov_pc.w - m, m, d.Width, d.Height, 0.72f);
        }
        if (vis) {   // 1.4.2: right of the game's list, inside 6% side margins and clear of the bottom button bar
          int pxx = (int)d.Width * 94 / 100 - ov_pm.w, pyy = (int)d.Height * 24 / 100;
          if (pxx < (int)d.Width * 45 / 100) pxx = (int)d.Width * 45 / 100;
          if (pyy + ov_pm.h > (int)d.Height * 86 / 100) pyy = (int)d.Height * 86 / 100 - ov_pm.h;
          if (pyy < 0) pyy = 0;
          ov_draw_panel(x, &ov_pm, pxx, pyy, d.Width, d.Height, 1.0f);
        }
        st_apply(x, &ov_st); st_release(&ov_st);
      }
      RL(rtv);
    }
    RL(x); RL(dev); RL(bb);
  } __except (EXCEPTION_EXECUTE_HANDLER) {
    ov_broken = 1; ov_open = 0; slog("menu: FAULT %08lx -- in-game menu switched off, game continues", GetExceptionCode());
  }
}
