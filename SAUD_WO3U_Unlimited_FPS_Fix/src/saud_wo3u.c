// SAUD WO3U Unlimited FPS Fix -- version.dll proxy for WO3U.exe (WARRIORS OROCHI 3 Ultimate Definitive Edition, Steam).
// Original code. Contains no game code or data. The game's Steam DRM wrapper is not touched: this DLL only hooks
// imported Windows / DXGI functions at run time (import table + DXGI vtables), nothing is written to the game's code.
//
// Fixes (all switchable in SAUD_WO3U.ini):
//  * RefreshFix  : the game derives its effect time step from the display refresh rate it reads from DWM
//                  (time step = frame divisor / refresh). Above 60 Hz effects step too slowly and some Musou effects
//                  (Ma Chao etc.) break into black blocks. The game's logic runs at 60 ticks/s, so DWM is reported as
//                  60 Hz to the game; the real refresh rate is still used for the display mode.
//  * Limiter     : the game's 60 fps limiter busy-waits (Sleep(0) + timer polling ~10 million times/s, one CPU core at
//                  100%). It is replaced by a high-resolution waitable timer with a short final spin: same timing,
//                  far less CPU.
//  * Fullscreen refresh: in exclusive fullscreen the display mode can be chosen so 60 fps divides evenly
//                  (e.g. 120 Hz on a 144 Hz monitor), removing the 2-3-2-3 judder of 60 fps on 144 Hz.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d11.h>
#include <dxgi1_6.h>
#include <dwmapi.h>
#include <xinput.h>
#include <intrin.h>
#include <stdio.h>
#include <string.h>
#include <stdarg.h>
#include <share.h>
#include <math.h>
#include <stdlib.h>

#ifndef SAUD_DEV
#define SAUD_DEV 1
#endif
#define SAUD_VERSION "1.4.4"

// ---------------------------------------------------------------------------------------------------------------
// version.dll forwarding (all 17 exports, so other modules importing VERSION.dll keep working)
void *g_ver[17];
static const char *k_ver_names[17] = {
  "GetFileVersionInfoA","GetFileVersionInfoByHandle","GetFileVersionInfoExA","GetFileVersionInfoExW",
  "GetFileVersionInfoSizeA","GetFileVersionInfoSizeExA","GetFileVersionInfoSizeExW","GetFileVersionInfoSizeW",
  "GetFileVersionInfoW","VerFindFileA","VerFindFileW","VerInstallFileA","VerInstallFileW",
  "VerLanguageNameA","VerLanguageNameW","VerQueryValueA","VerQueryValueW" };
#define VSTUB(i, n) __attribute__((naked)) void px_##n(void) { __asm__ volatile("jmpq *(g_ver+8*" #i ")(%rip)"); }
VSTUB(0, GetFileVersionInfoA) VSTUB(1, GetFileVersionInfoByHandle) VSTUB(2, GetFileVersionInfoExA)
VSTUB(3, GetFileVersionInfoExW) VSTUB(4, GetFileVersionInfoSizeA) VSTUB(5, GetFileVersionInfoSizeExA)
VSTUB(6, GetFileVersionInfoSizeExW) VSTUB(7, GetFileVersionInfoSizeW) VSTUB(8, GetFileVersionInfoW)
VSTUB(9, VerFindFileA) VSTUB(10, VerFindFileW) VSTUB(11, VerInstallFileA) VSTUB(12, VerInstallFileW)
VSTUB(13, VerLanguageNameA) VSTUB(14, VerLanguageNameW) VSTUB(15, VerQueryValueA) VSTUB(16, VerQueryValueW)

static void load_real_version(void) {
  char p[MAX_PATH]; GetSystemDirectoryA(p, MAX_PATH); strcat_s(p, MAX_PATH, "\\version.dll");
  HMODULE h = LoadLibraryA(p);
  for (int i = 0; i < 17; i++) g_ver[i] = h ? (void *)GetProcAddress(h, k_ver_names[i]) : NULL;
}

// ---------------------------------------------------------------------------------------------------------------
// config / logging
static char g_dir[MAX_PATH], g_ini[MAX_PATH];
static HMODULE g_exe; static ULONG_PTR g_exe_lo, g_exe_hi;
static FILE *g_log; static CRITICAL_SECTION g_logcs;
static int cfg_refreshfix = 1, cfg_limiter = 1, cfg_fsrefresh = -1 /* -1 auto, 0 game default, else Hz */, cfg_stats = 1;
static int cfg_probe = 0, cfg_sandbox = 0, cfg_auto = 0;
static char cfg_sandbox_dir[MAX_PATH];
static int cfg_ip = 0; static int cfg_flip = 1; static DXGI_FORMAT g_bb_srgb; static void *g_bb_ptr[4];
static int g_desktop_hz, g_mode_hz, g_fullscreen, cfg_vsyncpace = 1, cfg_lowlat = 0, cfg_borderless = 1, g_bl_on, cfg_fps = 60, g_tearing;
static int ov_open, ov_hold;         // in-game menu open (or just closed, button still held): the game gets no input
static int cfg_vsync = 1, cfg_counter = 0, cfg_cnt_pos = 1;   // FPS counter: 1 top-right (default), 0 top-left
static void ov_paint(IDXGISwapChain *sc);
static volatile LONG g_gen_total;    // generated (in-between) frames shown, counted apart from native frames

static void slog(const char *fmt, ...) {
  if (!g_log) return;
  EnterCriticalSection(&g_logcs);
  SYSTEMTIME st; GetLocalTime(&st);
  fprintf(g_log, "%02d:%02d:%02d.%03d ", st.wHour, st.wMinute, st.wSecond, st.wMilliseconds);
  va_list a; va_start(a, fmt); vfprintf(g_log, fmt, a); va_end(a);
  fputc('\n', g_log); fflush(g_log);
  LeaveCriticalSection(&g_logcs);
}
static int ini_int(const char *sec, const char *key, int def) { return GetPrivateProfileIntA(sec, key, def, g_ini); }
static ULONG_PTR rva(void *ra) { ULONG_PTR a = (ULONG_PTR)ra; return (a >= g_exe_lo && a < g_exe_hi) ? a - g_exe_lo : 0xFFFFFFFF; }

static double g_qpf; static LONGLONG g_qpf_i;
static LONGLONG qpc_now(void) { LARGE_INTEGER c; QueryPerformanceCounter(&c); return c.QuadPart; }
static double now_ms(void) { return qpc_now() * 1000.0 / g_qpf; }

// ---------------------------------------------------------------------------------------------------------------
// caller statistics (dev probe)
typedef struct { ULONG_PTR rva; LONG n; double sum; } Site;
#define NSITE 64
typedef struct { const char *name; Site s[NSITE]; } SiteTab;
static SiteTab t_sleep = {"Sleep"}, t_qpc = {"QPC"}, t_wait = {"WaitForSingleObject"}, t_dwm = {"DwmTiming"};
static void site_add(SiteTab *t, void *ra, double v) {
  if (!cfg_probe) return;
  ULONG_PTR r = rva(ra);
  for (int i = 0; i < NSITE; i++) {
    if (t->s[i].rva == r) { InterlockedIncrement(&t->s[i].n); t->s[i].sum += v; return; }
    if (t->s[i].rva == 0 && InterlockedCompareExchangePointer((void **)&t->s[i].rva, (void *)r, 0) == 0) {
      InterlockedIncrement(&t->s[i].n); t->s[i].sum += v; return; }
  }
}
static void site_dump(SiteTab *t, double secs) {
  for (int i = 0; i < NSITE && t->s[i].rva; i++) {
    LONG n = InterlockedExchange(&t->s[i].n, 0); double s = t->s[i].sum; t->s[i].sum = 0;
    if (n) slog("  %-20s rva %08llx  %9.1f/s  avg %.3f", t->name, (unsigned long long)t->s[i].rva, n / secs, s / n);
  }
}

// ---------------------------------------------------------------------------------------------------------------
// IAT hooking on WO3U.exe (by imported name or ordinal; the import table is not encrypted by the DRM wrapper)
static void *iat_hook(const char *dll, const char *name, WORD ord, void *hook) {
  BYTE *b = (BYTE *)g_exe; IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)(b + ((IMAGE_DOS_HEADER *)b)->e_lfanew);
  IMAGE_DATA_DIRECTORY d = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
  if (!d.VirtualAddress) return NULL;
  for (IMAGE_IMPORT_DESCRIPTOR *id = (IMAGE_IMPORT_DESCRIPTOR *)(b + d.VirtualAddress); id->Name; id++) {
    if (_stricmp((char *)(b + id->Name), dll)) continue;
    IMAGE_THUNK_DATA64 *nt_ = (IMAGE_THUNK_DATA64 *)(b + (id->OriginalFirstThunk ? id->OriginalFirstThunk : id->FirstThunk));
    IMAGE_THUNK_DATA64 *at = (IMAGE_THUNK_DATA64 *)(b + id->FirstThunk);
    for (; nt_->u1.AddressOfData; nt_++, at++) {
      int hit;
      if (IMAGE_SNAP_BY_ORDINAL64(nt_->u1.Ordinal)) hit = ord && IMAGE_ORDINAL64(nt_->u1.Ordinal) == ord;
      else hit = name && !strcmp((char *)((IMAGE_IMPORT_BY_NAME *)(b + nt_->u1.AddressOfData))->Name, name);
      if (!hit) continue;
      void *orig = (void *)at->u1.Function; DWORD op;
      VirtualProtect(&at->u1.Function, 8, PAGE_READWRITE, &op); at->u1.Function = (ULONGLONG)hook;
      VirtualProtect(&at->u1.Function, 8, op, &op);
      return orig;
    }
  }
  return NULL;
}
static void vt_hook(void **vt, int idx, void *hook, void **orig) {
  if (vt[idx] == hook) return;
  DWORD op; VirtualProtect(&vt[idx], 8, PAGE_READWRITE, &op);
  if (orig && !*orig) *orig = vt[idx];
  vt[idx] = hook; VirtualProtect(&vt[idx], 8, op, &op);
}

// ---------------------------------------------------------------------------------------------------------------
// Frame limiter: the game's wait loop is  do { Sleep(0); t = GetTime(); } while (t < target);  with the target held in
// RDI (callee-saved, so still valid inside Sleep). A naked thunk hands RDI and the return address to C. When the value
// is a plausible QPC deadline less than two frames away, we sleep on a high-resolution timer until ~1 ms before it; the
// game's own loop then finishes the last part, so its timing is unchanged.
static void (WINAPI *o_Sleep)(DWORD);
static HANDLE g_hrtimer;
static LONG g_lim_waits; static double g_lim_slept_ms;
static ULONG_PTR g_lim_site;   // RVA of the limiter's Sleep(0) return address, learned at run time
__attribute__((used)) void WINAPI h_Sleep_c(DWORD ms, ULONGLONG caller_rdi, void *ret) {
  site_add(&t_sleep, ret, ms);
  if (ms == 0 && cfg_limiter && g_hrtimer) {
    ULONG_PTR r = rva(ret);
    // the limiter's loop: "call [rip+Sleep]" immediately followed by "call GetTime"
    if (r != 0xFFFFFFFF && (g_lim_site ? g_lim_site == r : (((BYTE *)ret)[-6] == 0xFF && ((BYTE *)ret)[-5] == 0x15 && ((BYTE *)ret)[0] == 0xE8))) {
      LONGLONG now = qpc_now(), rem = (LONGLONG)caller_rdi - now;
      if (rem > 0 && rem < g_qpf_i / 15) {               // a deadline up to ~67 ms ahead: the frame limiter
        if (!g_lim_site) { g_lim_site = r; slog("limiter: frame-limiter wait found at rva %08llx", (unsigned long long)r); }
        LONGLONG margin = g_qpf_i / 1000;                  // leave 1 ms for the game's own spin
        if (rem > margin + g_qpf_i / 2000) {
          LARGE_INTEGER due; due.QuadPart = -(LONGLONG)((rem - margin) * 10000000.0 / g_qpf);
          if (SetWaitableTimerEx(g_hrtimer, &due, 0, NULL, NULL, NULL, 0)) {
            WaitForSingleObject(g_hrtimer, 100);
            InterlockedIncrement(&g_lim_waits); g_lim_slept_ms += (rem - margin) * 1000.0 / g_qpf;
          }
        }
        YieldProcessor(); return;
      }
    }
  }
  o_Sleep(ms);
}
__attribute__((naked)) void h_Sleep(void) { __asm__ volatile("movq %rdi, %rdx\n\tmovq (%rsp), %r8\n\tjmp h_Sleep_c"); }

static BOOL (WINAPI *o_QPC)(LARGE_INTEGER *);
static BOOL WINAPI h_QPC(LARGE_INTEGER *c) { site_add(&t_qpc, _ReturnAddress(), 0); return o_QPC(c); }
static DWORD (WINAPI *o_WFSO)(HANDLE, DWORD);
static DWORD WINAPI h_WFSO(HANDLE h, DWORD ms) { site_add(&t_wait, _ReturnAddress(), ms == INFINITE ? -1 : ms); return o_WFSO(h, ms); }

// ---------------------------------------------------------------------------------------------------------------
// Refresh-rate fix: report 60 Hz composition timing to the game (its logic/effect rate), keep the real value for us.
static HRESULT (WINAPI *o_Dwm)(HWND, DWM_TIMING_INFO *);
static LONG g_dwm_logged; static double g_real_refresh;
static HRESULT WINAPI h_Dwm(HWND w, DWM_TIMING_INFO *ti) {
  HRESULT hr = o_Dwm(w, ti);
  if (SUCCEEDED(hr) && ti) {
    if (ti->rateRefresh.uiDenominator) g_real_refresh = (double)ti->rateRefresh.uiNumerator / ti->rateRefresh.uiDenominator;
    site_add(&t_dwm, _ReturnAddress(), g_real_refresh);
    if (cfg_refreshfix) {
      ti->rateRefresh.uiNumerator = 60; ti->rateRefresh.uiDenominator = 1;
      ti->rateCompose.uiNumerator = 60; ti->rateCompose.uiDenominator = 1;
      ti->qpcRefreshPeriod = (ULONGLONG)(g_qpf_i / 60);
    }
    if (InterlockedIncrement(&g_dwm_logged) <= 4)
      slog("DWM timing: real refresh %.3f Hz, reported to game %u/%u (caller rva %08llx)", g_real_refresh,
           ti->rateRefresh.uiNumerator, ti->rateRefresh.uiDenominator, (unsigned long long)rva(_ReturnAddress()));
  }
  return hr;
}

// ---------------------------------------------------------------------------------------------------------------
// sandbox (dev): settings registry + Documents folder redirected, so test runs never touch the player's own data
static LSTATUS (WINAPI *o_RegOpenKeyExA)(HKEY, LPCSTR, DWORD, REGSAM, PHKEY);
static LSTATUS (WINAPI *o_RegCreateKeyExA)(HKEY, LPCSTR, DWORD, LPSTR, DWORD, REGSAM, const LPSECURITY_ATTRIBUTES, PHKEY, LPDWORD);
static const char *sb_key(LPCSTR k, char *buf) {
  if (!cfg_sandbox || !k) return k;
  if (!_strnicmp(k, "Software\\KoeiTecmo", 18)) { sprintf_s(buf, 512, "Software\\SAUD_WO3U_Sandbox\\KoeiTecmo%s", k + 18); return buf; }
  return k;
}
static LSTATUS WINAPI h_RegOpenKeyExA(HKEY r, LPCSTR k, DWORD o, REGSAM s, PHKEY out) {
  char b[512]; return o_RegOpenKeyExA(r, sb_key(k, b), o, s, out); }
static LSTATUS WINAPI h_RegCreateKeyExA(HKEY r, LPCSTR k, DWORD res, LPSTR c, DWORD o, REGSAM s, const LPSECURITY_ATTRIBUTES sa, PHKEY out, LPDWORD disp) {
  char b[512]; return o_RegCreateKeyExA(r, sb_key(k, b), res, c, o, s, sa, out, disp); }
static BOOL (WINAPI *o_SHGSFPA)(HWND, LPSTR, int, BOOL);
static BOOL WINAPI h_SHGSFPA(HWND w, LPSTR p, int csidl, BOOL create) {
  BOOL r = o_SHGSFPA(w, p, csidl, create);
  if (cfg_sandbox && (csidl & 0xFF) == 5 /*CSIDL_PERSONAL*/) { strcpy_s(p, MAX_PATH, cfg_sandbox_dir); CreateDirectoryA(p, NULL); r = TRUE; }
  return r;
}

// ---------------------------------------------------------------------------------------------------------------
// automation (dev): command file -> virtual XInput pad, backbuffer screenshots
static DWORD (WINAPI *o_XGetState)(DWORD, XINPUT_STATE *);
static volatile LONG g_pad[7], g_pad_on; static DWORD g_auto_pkt;
static volatile LONG g_shot_req; static char g_shot_name[MAX_PATH];
static DWORD xin_read(DWORD i, XINPUT_STATE *s) {   // automation pad (dev) or the real controller
  if (cfg_auto && i == 0 && g_pad_on) {
    memset(s, 0, sizeof *s); s->dwPacketNumber = ++g_auto_pkt;
    s->Gamepad.wButtons = (WORD)g_pad[0]; s->Gamepad.bLeftTrigger = (BYTE)g_pad[1]; s->Gamepad.bRightTrigger = (BYTE)g_pad[2];
    s->Gamepad.sThumbLX = (SHORT)g_pad[3]; s->Gamepad.sThumbLY = (SHORT)g_pad[4];
    s->Gamepad.sThumbRX = (SHORT)g_pad[5]; s->Gamepad.sThumbRY = (SHORT)g_pad[6];
    return ERROR_SUCCESS;
  }
  return o_XGetState ? o_XGetState(i, s) : ERROR_DEVICE_NOT_CONNECTED;
}
// Controller priority (1.3.1): moving the mouse while playing with a controller made the game's input fight (cursor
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
  if ((ov_open || ov_hold) && r == ERROR_SUCCESS && s) { DWORD pk = s->dwPacketNumber; memset(s, 0, sizeof *s); s->dwPacketNumber = pk; }
  return r;
}
static DWORD WINAPI auto_thread(void *p) {
  char f[MAX_PATH], line[512]; sprintf_s(f, MAX_PATH, "%s\\saud_cmd.txt", g_dir);
  for (;;) {
    FILE *fp;
    if (!fopen_s(&fp, f, "r")) {
      char cmds[64][128]; int n = 0;
      while (n < 64 && fgets(line, sizeof line, fp)) { strncpy_s(cmds[n], 128, line, _TRUNCATE); n++; }
      fclose(fp); DeleteFileA(f);
      for (int i = 0; i < n; i++) {
        long v[8]; char name[128];
        if (sscanf_s(cmds[i], "pad %lx %ld %ld %ld %ld %ld %ld %ld", &v[0], &v[1], &v[2], &v[3], &v[4], &v[5], &v[6], &v[7]) == 8) {
          for (int k = 0; k < 7; k++) g_pad[k] = v[k];
          g_pad_on = 1; Sleep(v[7]);
          for (int k = 0; k < 7; k++) g_pad[k] = 0;
          Sleep(80);
        } else if (sscanf_s(cmds[i], "shot %127s", name, (unsigned)sizeof name) == 1) {
          sprintf_s(g_shot_name, MAX_PATH, "%s\\shots\\%s.bmp", g_dir, name); g_shot_req = 1;
          for (int t = 0; t < 200 && g_shot_req; t++) Sleep(5);
        } else if (sscanf_s(cmds[i], "wait %ld", &v[0]) == 1) Sleep(v[0]);
        else if (sscanf_s(cmds[i], "dump %127s", name, (unsigned)sizeof name) == 1) {
          // dev: snapshot of the game's writable image sections (to find UI state variables by comparing screens)
          char p2[MAX_PATH]; sprintf_s(p2, MAX_PATH, "%s\\shots\\%s.mem", g_dir, name); FILE *mf;
          if (!fopen_s(&mf, p2, "wb")) {
            BYTE *b = (BYTE *)g_exe; IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)(b + ((IMAGE_DOS_HEADER *)b)->e_lfanew);
            IMAGE_SECTION_HEADER *sh = IMAGE_FIRST_SECTION(nt);
            for (int sct = 0; sct < nt->FileHeader.NumberOfSections; sct++) {
              if (!(sh[sct].Characteristics & IMAGE_SCN_MEM_WRITE)) continue;
              DWORD rva = sh[sct].VirtualAddress, sz = sh[sct].Misc.VirtualSize;
              for (DWORD o = 0; o < sz; o += 4096) { DWORD n2 = sz - o < 4096 ? sz - o : 4096; MEMORY_BASIC_INFORMATION mbi;
                if (VirtualQuery(b + rva + o, &mbi, sizeof mbi) && mbi.State == MEM_COMMIT && !(mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD))) {
                  DWORD hdr[2] = {rva + o, n2}; fwrite(hdr, 8, 1, mf); fwrite(b + rva + o, 1, n2, mf); } }
            }
            fclose(mf); slog("dump %s written", name);
          }
        }
        else if (!strncmp(cmds[i], "release", 7)) g_pad_on = 0;
        else if (!strncmp(cmds[i], "mark", 4)) slog("MARK %s", cmds[i] + 4);
      }
      char done[MAX_PATH]; sprintf_s(done, MAX_PATH, "%s\\saud_cmd.done", g_dir);
      FILE *d; if (!fopen_s(&d, done, "w")) { fprintf(d, "%d\n", n); fclose(d); }
    }
    Sleep(5);
  }
  return 0;
}
static void write_tex(ID3D11Texture2D *bb) {   // bb: caller's reference (kept)
  ID3D11Device *dev = NULL; ID3D11DeviceContext *ctx = NULL; ID3D11Texture2D *st = NULL;
  bb->lpVtbl->AddRef(bb);
  D3D11_TEXTURE2D_DESC d; bb->lpVtbl->GetDesc(bb, &d);
  bb->lpVtbl->GetDevice(bb, &dev); dev->lpVtbl->GetImmediateContext(dev, &ctx);
  d.Usage = D3D11_USAGE_STAGING; d.BindFlags = 0; d.CPUAccessFlags = D3D11_CPU_ACCESS_READ; d.MiscFlags = 0; d.SampleDesc.Count = 1; d.SampleDesc.Quality = 0;
  if (SUCCEEDED(dev->lpVtbl->CreateTexture2D(dev, &d, NULL, &st))) {
    ctx->lpVtbl->CopyResource(ctx, (ID3D11Resource *)st, (ID3D11Resource *)bb);
    D3D11_MAPPED_SUBRESOURCE m;
    if (SUCCEEDED(ctx->lpVtbl->Map(ctx, (ID3D11Resource *)st, 0, D3D11_MAP_READ, 0, &m))) {
      int bgr = (d.Format == DXGI_FORMAT_B8G8R8A8_UNORM || d.Format == DXGI_FORMAT_B8G8R8A8_UNORM_SRGB || d.Format == DXGI_FORMAT_B8G8R8X8_UNORM);
      char dir[MAX_PATH]; sprintf_s(dir, MAX_PATH, "%s\\shots", g_dir); CreateDirectoryA(dir, NULL);
      FILE *fp; if (!fopen_s(&fp, g_shot_name, "wb")) {
        DWORD rowb = d.Width * 3, pad = (4 - rowb % 4) % 4, sz = (rowb + pad) * d.Height;
        BITMAPFILEHEADER fh = {0x4D42, 54 + sz, 0, 0, 54}; BITMAPINFOHEADER ih = {40, (LONG)d.Width, (LONG)d.Height, 1, 24, 0, sz};
        fwrite(&fh, 14, 1, fp); fwrite(&ih, 40, 1, fp);
        BYTE *row = (BYTE *)malloc(rowb + pad); memset(row, 0, rowb + pad);
        for (int y = (int)d.Height - 1; y >= 0; y--) {
          BYTE *s = (BYTE *)m.pData + (size_t)y * m.RowPitch;
          for (UINT x = 0; x < d.Width; x++) {
            if (bgr) { row[x*3] = s[x*4]; row[x*3+1] = s[x*4+1]; row[x*3+2] = s[x*4+2]; }
            else { row[x*3] = s[x*4+2]; row[x*3+1] = s[x*4+1]; row[x*3+2] = s[x*4]; }
          }
          fwrite(row, rowb + pad, 1, fp);
        }
        free(row); fclose(fp); slog("shot %s (%ux%u fmt %d)", g_shot_name, d.Width, d.Height, d.Format);
      }
      ctx->lpVtbl->Unmap(ctx, (ID3D11Resource *)st, 0);
    }
    st->lpVtbl->Release(st);
  }
  ctx->lpVtbl->Release(ctx); dev->lpVtbl->Release(dev); bb->lpVtbl->Release(bb);
}
static void write_shot(IDXGISwapChain *sc) {
  ID3D11Texture2D *bb = NULL;
  if (FAILED(sc->lpVtbl->GetBuffer(sc, 0, &IID_ID3D11Texture2D, (void **)&bb))) return;
  write_tex(bb); bb->lpVtbl->Release(bb);
}

// ---------------------------------------------------------------------------------------------------------------
// DXGI: swap chain creation / fullscreen display mode / Present statistics
static HRESULT (STDMETHODCALLTYPE *o_Present)(IDXGISwapChain *, UINT, UINT);
static HRESULT (STDMETHODCALLTYPE *o_Resize)(IDXGISwapChain *, UINT, UINT, UINT, DXGI_FORMAT, UINT);
static HRESULT (STDMETHODCALLTYPE *o_ResizeTarget)(IDXGISwapChain *, const DXGI_MODE_DESC *);
static HRESULT (STDMETHODCALLTYPE *o_SetFS)(IDXGISwapChain *, BOOL, IDXGIOutput *);
static HRESULT (STDMETHODCALLTYPE *o_GetFS)(IDXGISwapChain *, BOOL *, IDXGIOutput **);
static HRESULT (STDMETHODCALLTYPE *o_CreateSC)(IDXGIFactory *, IUnknown *, DXGI_SWAP_CHAIN_DESC *, IDXGISwapChain **);

// Pick the fullscreen refresh rate for width x height: config value, or (auto) the highest supported rate that is a
// whole multiple of 60 (even frame pacing for the game's 60 fps), falling back to the game's request.
static int pick_refresh(UINT w, UINT h, DXGI_RATIONAL *out) {
  if (!w || !h) return 0;
  int want = cfg_fsrefresh == 0 ? g_desktop_hz : cfg_fsrefresh;   // 0: keep the desktop's refresh rate
  DEVMODEA dm; int best = 0; memset(&dm, 0, sizeof dm); dm.dmSize = sizeof dm;
  for (DWORD i = 0; EnumDisplaySettingsA(NULL, i, &dm); i++) {
    if (dm.dmPelsWidth != w || dm.dmPelsHeight != h) continue;
    int hz = (int)dm.dmDisplayFrequency;
    if (want > 0) { if (hz == want) best = hz; }
    else if (hz % 60 == 0 && hz > best) best = hz;
  }
  if (!best) return 0;
  out->Numerator = best; out->Denominator = 1; return best;
}


static DXGI_FORMAT srgb_to_unorm(DXGI_FORMAT f) {
  if (f == DXGI_FORMAT_B8G8R8A8_UNORM_SRGB) return DXGI_FORMAT_B8G8R8A8_UNORM;
  if (f == DXGI_FORMAT_R8G8B8A8_UNORM_SRGB) return DXGI_FORMAT_R8G8B8A8_UNORM;
  return f;
}
// flip model: back buffers are UNORM; the game's render-target views on them get the original sRGB format back
static HRESULT (STDMETHODCALLTYPE *o_CreateRTV)(ID3D11Device *, ID3D11Resource *, const D3D11_RENDER_TARGET_VIEW_DESC *, ID3D11RenderTargetView **);
static HRESULT STDMETHODCALLTYPE h_CreateRTV(ID3D11Device *d, ID3D11Resource *r, const D3D11_RENDER_TARGET_VIEW_DESC *desc, ID3D11RenderTargetView **out) {
  if (g_bb_srgb && r) for (int i = 0; i < 4; i++) if (g_bb_ptr[i] == r) {
    D3D11_RENDER_TARGET_VIEW_DESC nd; memset(&nd, 0, sizeof nd);
    if (desc) nd = *desc; else nd.ViewDimension = D3D11_RTV_DIMENSION_TEXTURE2D;
    if (!desc || srgb_to_unorm(nd.Format) == srgb_to_unorm(g_bb_srgb) || nd.Format == DXGI_FORMAT_UNKNOWN) nd.Format = g_bb_srgb;
    return o_CreateRTV(d, r, &nd, out);
  }
  return o_CreateRTV(d, r, desc, out);
}
static HRESULT (STDMETHODCALLTYPE *o_GetBuffer)(IDXGISwapChain *, UINT, REFIID, void **);
static HRESULT STDMETHODCALLTYPE h_GetBuffer(IDXGISwapChain *sc, UINT i, REFIID id, void **out) {
  HRESULT hr = o_GetBuffer(sc, i, id, out);
  if (SUCCEEDED(hr) && out && *out && i < 4) {
    IUnknown *u = NULL; ((IUnknown *)*out)->lpVtbl->QueryInterface((IUnknown *)*out, &IID_ID3D11Resource, (void **)&u);
    if (u) { g_bb_ptr[i] = u; u->lpVtbl->Release(u); }
  }
  return hr;
}
#include "ctxwrap.c"
#include "interp11.c"
#include "interp11_present.c"
#include "overlay.c"
#include "native_vsync.c"   // 1.4.0: the game's own Graphics Settings frame rate row extended
#if SAUD_DEV
#include "d3d11_probe.c"
#endif
static LONG g_presents; static LONG g_sync_hist[5]; static double g_last_present, g_int_max, g_int_sum, g_int_sq, g_stat_t0;
static FILETIME g_cpu_k0, g_cpu_u0;
static LONGLONG g_call_qpc[256]; static double g_lat_sum; static LONG g_lat_n; static int g_k_logged;
static UINT g_fs_lastpc, g_fs_lastrc; static LONG g_rc_hist[8], g_rc_n;   // refreshes per displayed frame (1..6, 7=more)
#if SAUD_DEV
static int g_text_dumped;
static void dump_image_once(void) {   // dev-only: in-memory image for local disassembly; never shipped
  if (g_text_dumped || !cfg_probe || !ini_int("Dev", "DumpImage", 0)) return; g_text_dumped = 1;
  BYTE *b = (BYTE *)g_exe; IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)(b + ((IMAGE_DOS_HEADER *)b)->e_lfanew);
  char p[MAX_PATH]; sprintf_s(p, MAX_PATH, "%s\\saud_probe_image.bin", g_dir);
  FILE *fp; if (fopen_s(&fp, p, "wb")) return; fwrite(b, 1, nt->OptionalHeader.SizeOfImage, fp); fclose(fp);
}
#endif
static void stats_tick(void) {
  double t = now_ms();
  if (g_stat_t0 == 0) {
    g_stat_t0 = t; FILETIME a, b; GetProcessTimes(GetCurrentProcess(), &a, &b, &g_cpu_k0, &g_cpu_u0); return; }
  double secs = (t - g_stat_t0) / 1000.0; if (secs < 5) return;
  LONG n = InterlockedExchange(&g_presents, 0);
  FILETIME a, b, k, u; GetProcessTimes(GetCurrentProcess(), &a, &b, &k, &u);
  double cpu = ((((ULONGLONG)k.dwHighDateTime << 32 | k.dwLowDateTime) - ((ULONGLONG)g_cpu_k0.dwHighDateTime << 32 | g_cpu_k0.dwLowDateTime)) +
                (((ULONGLONG)u.dwHighDateTime << 32 | u.dwLowDateTime) - ((ULONGLONG)g_cpu_u0.dwHighDateTime << 32 | g_cpu_u0.dwLowDateTime))) / 1e7;
  g_cpu_k0 = k; g_cpu_u0 = u;
  double avg = n ? g_int_sum / n : 0, sd = n ? sqrt(g_int_sq / n - avg * avg) : 0;
  if (cfg_stats)
    slog("stats: native present %.2f fps | frame %.2f ms (sd %.2f, max %.2f) | sync %ld/%ld/%ld | game CPU %.0f%% of one core | limiter waits %ld (%.1f ms/s) | display %.1f Hz",
         n / secs, avg, sd, g_int_max, g_sync_hist[0], g_sync_hist[1], g_sync_hist[2], cpu / secs * 100.0,
         InterlockedExchange(&g_lim_waits, 0), g_lim_slept_ms / secs, g_real_refresh);
  if (g_rc_n) {
    LONG t = 0, mx = 0; for (int i = 1; i < 8; i++) { t += g_rc_hist[i]; if (g_rc_hist[i] > mx) mx = g_rc_hist[i]; }
    slog("  on-screen pacing (refreshes each game frame stayed on screen): 1:%ld 2:%ld 3:%ld 4:%ld 5+:%ld  -> %s",
         g_rc_hist[1], g_rc_hist[2], g_rc_hist[3], g_rc_hist[4], g_rc_hist[5] + g_rc_hist[6] + g_rc_hist[7],
         (t && mx * 100 / t >= 97) ? "even" : "uneven");
    memset(g_rc_hist, 0, sizeof g_rc_hist); g_rc_n = 0;
  }
  {
    if (cfg_ip && ip_on) { LONG m = InterlockedExchange(&ip_made, 0), k = InterlockedExchange(&ip_skipped, 0);
      slog("  in-between (interpolated) frames: %ld rendered, %ld frames without one, %.2f ms per in-between frame | blended constant uploads %lld of %lld, blocks kept (jump) %lld, camera cuts %ld, rejected by safety check %ld, ambiguous pairs kept %lld, pixel-shader-only uploads kept %lld",
           m, k, m ? ip_cost_ms / m : 0.0, ip_stat_blend, ip_stat_up, ip_stat_jump, InterlockedExchange(&ip_stat_cuts, 0), InterlockedExchange(&ip_rejects, 0), ip_stat_amb, ip_stat_psonly); ip_stat_amb = 0; ip_stat_psonly = 0; ip_cost_ms = 0; ip_stat_blend = ip_stat_up = ip_stat_jump = 0;
      { LONG tn = InterlockedExchange(&ip_tm_n, 0); if (tn > 0) slog("  work per generated frame (spin waits excluded): replay %.2f + buffer restore %.2f + safety check %.2f + overlay %.2f + present %.2f = %.2f ms | generated %.0f/s, at most %d per game frame (wanted %d)",
          ip_tm_rep / tn, ip_tm_res / tn, ip_tm_q / tn, ip_tm_pnt / tn, ip_tm_prs / tn, (ip_tm_rep + ip_tm_res + ip_tm_q + ip_tm_pnt + ip_tm_prs) / tn, tn / (secs), ip_nlim, ip_n_want);
        ip_tm_rep = ip_tm_res = ip_tm_q = ip_tm_pnt = ip_tm_prs = 0; } }
    if (g_lat_n) slog("  present-to-display latency avg %.1f ms (%ld frames)", g_lat_sum / g_lat_n, g_lat_n);
    g_lat_sum = 0; g_lat_n = 0;
  }
  g_lim_slept_ms = 0; g_int_sum = g_int_sq = g_int_max = 0; memset(g_sync_hist, 0, sizeof g_sync_hist);
  site_dump(&t_sleep, secs); site_dump(&t_qpc, secs); site_dump(&t_wait, secs); site_dump(&t_dwm, secs);
  g_stat_t0 = t;
}
static HRESULT h_Present_impl(IDXGISwapChain *sc, UINT sync, UINT flags);
// Re-entrancy guard (1.3.1): overlays that hook Present (Steam's gameoverlayrenderer64.dll, capture tools) may call the
// swap chain's Present again from inside their hook. A nested call goes straight to the original so the mod never
// records, generates or draws frames twice on top of an overlay's half-finished state.
static __declspec(thread) int t_in_present;
static HRESULT STDMETHODCALLTYPE h_Present(IDXGISwapChain *sc, UINT sync, UINT flags) {
  if (t_in_present) return o_Present(sc, sync, flags);
  t_in_present = 1; HRESULT hr = h_Present_impl(sc, sync, flags); t_in_present = 0; return hr;
}
static HRESULT h_Present_impl(IDXGISwapChain *sc, UINT sync, UINT flags) {
  double t = now_ms();
  if (g_last_present) { double d = t - g_last_present; g_int_sum += d; g_int_sq += d * d; if (d > g_int_max) g_int_max = d; }
  g_last_present = t; InterlockedIncrement(&g_presents); g_sync_hist[sync < 4 ? sync : 4]++;
#if SAUD_DEV
  if (g_presents == 300) dump_image_once();
#endif
#if SAUD_DEV
  { static int tick; char df[MAX_PATH]; if ((++tick % 30) == 0) { sprintf_s(df, MAX_PATH, "%s\\saud_ipdump.txt", g_dir);
      if (GetFileAttributesA(df) != INVALID_FILE_ATTRIBUTES) { DeleteFileA(df); ip_shotpair_req = 1; } } }
  if (cfg_probe) px_frame();
  if (g_shot_req) { write_shot(sc); g_shot_req = 0; }
#endif
  stats_tick();
  nv_tick();
  // 30 fps: the engine's own half-rate mode (frame divisor N = 2, used by its movies). Every logic, animation and
  // timer step is multiplied by N, so the game keeps its normal speed with half the frames.
  if (cfg_fps == 30) *(volatile int *)((BYTE *)g_exe + 0xBA5368) = 2;
  // Vsync-locked pacing: when the display refresh is a whole multiple k of 60 Hz, present every k-th refresh so each
  // game frame stays on screen for exactly k refreshes (the game's own timer can drift against the display clock).
  UINT sync2 = sync;
  static LONG fs_poll;
  if ((++fs_poll & 31) == 1) { BOOL f = FALSE; if (SUCCEEDED((o_GetFS ? o_GetFS(sc, &f, NULL) : sc->lpVtbl->GetFullscreenState(sc, &f, NULL)))) {
    if (f != g_fullscreen) slog("exclusive fullscreen is now %s", f ? "ON" : "OFF (focus lost or windowed)"); g_fullscreen = f; } }
  int gen = cfg_ip && ip_on && (cfg_fps > 60 || cfg_fps == 0);   // generated in-between frames this frame
  if (cfg_vsyncpace && sync >= 1 && !gen) {
    int hz = g_fullscreen && g_mode_hz ? g_mode_hz : g_desktop_hz, k = (hz + 30) / 60;
    if (k >= 2 && abs(hz - 60 * k) <= 1) { sync2 = sync * k; if (sync2 > 4) sync2 = 4; }
    if (!g_k_logged || g_k_logged != (int)sync2 * 10 + sync) { g_k_logged = sync2 * 10 + sync;
      slog("pacing: display %d Hz, game sync %u -> present interval %u", hz, sync, sync2); }
  }
  UINT pflags = flags;
  if (!eff_vsync()) { sync2 = 0; if (g_tearing && !g_fullscreen) pflags |= DXGI_PRESENT_ALLOW_TEARING; }   // VSync off
  ov_frame(sc);   // in-game menu / FPS counter (drawn on the game's finished frame)
  LONGLONG callq = qpc_now();
  HRESULT hr;
  if (cfg_ip && ip_on) { ip_want = gen; hr = ip_present(sc, sync2, pflags, o_Present); }
  else hr = o_Present(sc, sync2, pflags);
  UINT lp; if (SUCCEEDED(sc->lpVtbl->GetLastPresentCount(sc, &lp))) g_call_qpc[lp & 255] = callq;
  DXGI_FRAME_STATISTICS fst;   // available in exclusive fullscreen / flip model
  if (SUCCEEDED(sc->lpVtbl->GetFrameStatistics(sc, &fst))) {
    if (g_fs_lastpc && fst.PresentCount == g_fs_lastpc + 1 && fst.PresentRefreshCount > g_fs_lastrc) {
      UINT d = fst.PresentRefreshCount - g_fs_lastrc; g_rc_hist[d < 7 ? d : 7]++; g_rc_n++;
    }
    if (fst.PresentCount != g_fs_lastpc && g_call_qpc[fst.PresentCount & 255] && fst.SyncQPCTime.QuadPart > g_call_qpc[fst.PresentCount & 255]) {
      double l = (fst.SyncQPCTime.QuadPart - g_call_qpc[fst.PresentCount & 255]) * 1000.0 / g_qpf;
      if (l < 200) { g_lat_sum += l; g_lat_n++; }
    }
    if (fst.PresentCount != g_fs_lastpc) { g_fs_lastpc = fst.PresentCount; g_fs_lastrc = fst.PresentRefreshCount; }
  }
  return hr;
}
static HRESULT STDMETHODCALLTYPE h_Resize(IDXGISwapChain *sc, UINT n, UINT w, UINT h, DXGI_FORMAT f, UINT fl) {
  ip_drop_refs();
  if (g_bb_srgb) { f = srgb_to_unorm(f); if (n && n < 2) n = 2; memset(g_bb_ptr, 0, sizeof g_bb_ptr); }
  if (g_tearing) fl |= DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING;
  slog("ResizeBuffers n %u %ux%u fmt %d flags %x", n, w, h, f, fl); return o_Resize(sc, n, w, h, f, fl); }
static HRESULT STDMETHODCALLTYPE h_ResizeTarget(IDXGISwapChain *sc, const DXGI_MODE_DESC *m) {
  if (g_bl_on) return S_OK;   // borderless: the window already covers the monitor
  DXGI_MODE_DESC md; if (m) md = *m; else memset(&md, 0, sizeof md);
  BOOL fs = FALSE; sc->lpVtbl->GetFullscreenState(sc, &fs, NULL);
  int hz = fs ? pick_refresh(md.Width, md.Height, &md.RefreshRate) : 0;
  slog("ResizeTarget %ux%u refresh %u/%u (fullscreen %d%s)", md.Width, md.Height, md.RefreshRate.Numerator,
       md.RefreshRate.Denominator, fs, hz ? ", refresh chosen by fix" : "");
  return o_ResizeTarget(sc, m ? &md : m);
}
// Borderless fullscreen: the stock game crashes when it leaves exclusive fullscreen (Alt+Tab, focus loss): its render
// thread keeps using views it freed during the switch. In borderless mode the swap chain stays windowed and the game's
// window covers the monitor, so a focus change never resizes anything. The game is told it is fullscreen.
static HWND g_bl_hwnd; static LONG_PTR g_bl_style, g_bl_exstyle; static RECT g_bl_rect;
static HRESULT STDMETHODCALLTYPE h_GetFS(IDXGISwapChain *sc, BOOL *fs, IDXGIOutput **o) {
  HRESULT hr = o_GetFS(sc, fs, o);
  if (SUCCEEDED(hr) && g_bl_on && fs) *fs = TRUE;
  return hr;
}
static void bl_enter(IDXGISwapChain *sc) {
  DXGI_SWAP_CHAIN_DESC d; if (FAILED(sc->lpVtbl->GetDesc(sc, &d)) || !d.OutputWindow) return;
  HWND w = d.OutputWindow;
  if (!g_bl_on) { g_bl_hwnd = w; g_bl_style = GetWindowLongPtrW(w, GWL_STYLE); g_bl_exstyle = GetWindowLongPtrW(w, GWL_EXSTYLE); GetWindowRect(w, &g_bl_rect); }
  MONITORINFO mi; mi.cbSize = sizeof mi; GetMonitorInfoW(MonitorFromWindow(w, MONITOR_DEFAULTTOPRIMARY), &mi);
  g_bl_on = 1;
  SetWindowLongPtrW(w, GWL_STYLE, (g_bl_style & ~(LONG_PTR)WS_OVERLAPPEDWINDOW) | WS_POPUP | WS_VISIBLE);
  SetWindowLongPtrW(w, GWL_EXSTYLE, g_bl_exstyle & ~(LONG_PTR)(WS_EX_DLGMODALFRAME | WS_EX_WINDOWEDGE | WS_EX_CLIENTEDGE | WS_EX_STATICEDGE));
  SetWindowPos(w, HWND_TOP, mi.rcMonitor.left, mi.rcMonitor.top, mi.rcMonitor.right - mi.rcMonitor.left, mi.rcMonitor.bottom - mi.rcMonitor.top,
               SWP_FRAMECHANGED | SWP_SHOWWINDOW | SWP_NOOWNERZORDER);
  IDXGIFactory *f = NULL;   // DXGI's own Alt+Enter would switch to exclusive fullscreen behind our back
  if (SUCCEEDED(sc->lpVtbl->GetParent(sc, &IID_IDXGIFactory, (void **)&f)) && f) { f->lpVtbl->MakeWindowAssociation(f, w, DXGI_MWA_NO_ALT_ENTER); f->lpVtbl->Release(f); }
  slog("borderless fullscreen: window covers the monitor %ldx%ld (no exclusive mode, Alt+Tab safe)", mi.rcMonitor.right - mi.rcMonitor.left, mi.rcMonitor.bottom - mi.rcMonitor.top);
}
static void bl_leave(void) {
  if (!g_bl_on) return; g_bl_on = 0;
  SetWindowLongPtrW(g_bl_hwnd, GWL_STYLE, g_bl_style); SetWindowLongPtrW(g_bl_hwnd, GWL_EXSTYLE, g_bl_exstyle);
  SetWindowPos(g_bl_hwnd, HWND_NOTOPMOST, g_bl_rect.left, g_bl_rect.top, g_bl_rect.right - g_bl_rect.left, g_bl_rect.bottom - g_bl_rect.top, SWP_FRAMECHANGED | SWP_SHOWWINDOW | SWP_NOOWNERZORDER);
  slog("borderless fullscreen: left (window restored)");
}
static HRESULT STDMETHODCALLTYPE h_SetFS(IDXGISwapChain *sc, BOOL fs, IDXGIOutput *o) {
  ip_drop_refs();
  if (cfg_borderless) {
    BOOL cur = FALSE; o_GetFS(sc, &cur, NULL);
    if (!cur) { if (fs) bl_enter(sc); else bl_leave(); g_fullscreen = 0; g_mode_hz = 0; return S_OK; }
  }
  HRESULT hr = o_SetFS(sc, fs, o);
  slog("SetFullscreenState %d -> %08lx", fs, hr);
  if (SUCCEEDED(hr)) { g_fullscreen = fs; if (!fs) g_mode_hz = 0; }
  if (SUCCEEDED(hr) && fs) {   // re-apply the display mode with the chosen refresh rate
    DXGI_SWAP_CHAIN_DESC d; sc->lpVtbl->GetDesc(sc, &d);
    DXGI_MODE_DESC md = d.BufferDesc;
    if (pick_refresh(md.Width, md.Height, &md.RefreshRate)) {
      HRESULT h2 = o_ResizeTarget(sc, &md);
      slog("fullscreen mode %ux%u @ %u Hz -> %08lx", md.Width, md.Height, md.RefreshRate.Numerator, h2);
      if (SUCCEEDED(h2)) g_mode_hz = md.RefreshRate.Numerator;
    }
  }
  return hr;
}
static HRESULT STDMETHODCALLTYPE h_CreateSC(IDXGIFactory *f, IUnknown *dev, DXGI_SWAP_CHAIN_DESC *d, IDXGISwapChain **out) {
  if (d) {
    if (!d->Windowed) pick_refresh(d->BufferDesc.Width, d->BufferDesc.Height, &d->BufferDesc.RefreshRate);
    slog("CreateSwapChain %ux%u fmt %d refresh %u/%u buffers %u windowed %d swapeffect %d flags %x",
         d->BufferDesc.Width, d->BufferDesc.Height, d->BufferDesc.Format, d->BufferDesc.RefreshRate.Numerator,
         d->BufferDesc.RefreshRate.Denominator, d->BufferCount, d->Windowed, d->SwapEffect, d->Flags);
  }
  DXGI_SWAP_CHAIN_DESC orig; if (d) orig = *d;
  if (d && cfg_flip && d->SwapEffect == DXGI_SWAP_EFFECT_DISCARD && d->SampleDesc.Count == 1) {
    g_bb_srgb = d->BufferDesc.Format != srgb_to_unorm(d->BufferDesc.Format) ? d->BufferDesc.Format : (DXGI_FORMAT)0;
    d->BufferDesc.Format = srgb_to_unorm(d->BufferDesc.Format);
    d->SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD; if (d->BufferCount < 2) d->BufferCount = 2;
    if (cfg_borderless) {   // VSync off in a borderless window needs tearing support on the swap chain
      IDXGIFactory5 *f5 = NULL; BOOL t = FALSE;
      if (SUCCEEDED(f->lpVtbl->QueryInterface(f, &IID_IDXGIFactory5, (void **)&f5)) && f5) {
        if (FAILED(f5->lpVtbl->CheckFeatureSupport(f5, DXGI_FEATURE_PRESENT_ALLOW_TEARING, &t, sizeof t))) t = FALSE; f5->lpVtbl->Release(f5); }
      if (t) { d->Flags |= DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING; g_tearing = 1; }
      slog("VSync off support (tearing in a borderless window): %s", t ? "yes" : "no");
    }
    slog("flip model: swap chain upgraded to FLIP_DISCARD (%u buffers, back buffer format %d, sRGB views %d)", d->BufferCount, d->BufferDesc.Format, g_bb_srgb);
  }
  int bl_now = 0; if (d && cfg_borderless && !d->Windowed) { d->Windowed = TRUE; bl_now = 1; }
  HRESULT hr = o_CreateSC(f, dev, d, out);
  if (FAILED(hr) && d && d->SwapEffect == DXGI_SWAP_EFFECT_FLIP_DISCARD) {   // fall back to the game's own swap chain
    slog("flip model: creation failed %08lx, using the game's original swap chain", hr); *d = orig; g_bb_srgb = 0; g_tearing = 0; hr = o_CreateSC(f, dev, d, out);
  }
  if (SUCCEEDED(hr) && out && *out && g_bb_srgb) {
    vt_hook(*(void ***)*out, 9, (void *)h_GetBuffer, (void **)&o_GetBuffer);
    vt_hook(*(void ***)dev, 9, (void *)h_CreateRTV, (void **)&o_CreateRTV);
  }
  if (SUCCEEDED(hr) && out && *out) {
    void **vt = *(void ***)*out;
    vt_hook(vt, 8, (void *)h_Present, (void **)&o_Present);
    vt_hook(vt, 10, (void *)h_SetFS, (void **)&o_SetFS);
    vt_hook(vt, 13, (void *)h_Resize, (void **)&o_Resize);
    vt_hook(vt, 14, (void *)h_ResizeTarget, (void **)&o_ResizeTarget);
    vt_hook(vt, 11, (void *)h_GetFS, (void **)&o_GetFS);
    if (bl_now) bl_enter(*out);
  }
  return hr;
}
static HRESULT (WINAPI *o_CreateDXGIFactory)(REFIID, void **);
static HRESULT WINAPI h_CreateDXGIFactory(REFIID r, void **f) {
  HRESULT hr = o_CreateDXGIFactory(r, f);
  if (SUCCEEDED(hr) && f && *f) {
    void **vt = *(void ***)*f; void *before = vt[10];
    vt_hook(vt, 10, (void *)h_CreateSC, (void **)&o_CreateSC);
    static LONG n; if (InterlockedIncrement(&n) <= 3) slog("CreateDXGIFactory: vtable %p CreateSwapChain %p -> %p (orig %p)", vt, before, vt[10], o_CreateSC);
  }
  return hr;
}

// The game creates its swap chain from the factory that owns the device's adapter, so hook that factory too.
static HRESULT (WINAPI *o_D3D11CreateDevice)(IDXGIAdapter *, D3D_DRIVER_TYPE, HMODULE, UINT, const D3D_FEATURE_LEVEL *, UINT, UINT,
                                             ID3D11Device **, D3D_FEATURE_LEVEL *, ID3D11DeviceContext **);
static HRESULT WINAPI h_D3D11CreateDevice(IDXGIAdapter *ad, D3D_DRIVER_TYPE dt, HMODULE sw, UINT fl, const D3D_FEATURE_LEVEL *fls,
                                          UINT nfl, UINT sdk, ID3D11Device **dev, D3D_FEATURE_LEVEL *ofl, ID3D11DeviceContext **ctx) {
  HRESULT hr = o_D3D11CreateDevice(ad, dt, sw, fl, fls, nfl, sdk, dev, ofl, ctx);
  if (SUCCEEDED(hr) && dev && *dev) {
    IDXGIDevice *dd = NULL; IDXGIAdapter *a = NULL; IDXGIFactory *f = NULL;
    if (SUCCEEDED((*dev)->lpVtbl->QueryInterface(*dev, &IID_IDXGIDevice, (void **)&dd))) {
      if (SUCCEEDED(dd->lpVtbl->GetAdapter(dd, &a))) {
        if (SUCCEEDED(a->lpVtbl->GetParent(a, &IID_IDXGIFactory, (void **)&f))) {
          vt_hook(*(void ***)f, 10, (void *)h_CreateSC, (void **)&o_CreateSC); f->lpVtbl->Release(f); }
        a->lpVtbl->Release(a);
      }
      dd->lpVtbl->Release(dd);
    }
    if (cfg_lowlat) {
      IDXGIDevice1 *d1 = NULL;
      if (SUCCEEDED((*dev)->lpVtbl->QueryInterface(*dev, &IID_IDXGIDevice1, (void **)&d1))) {
        HRESULT h = d1->lpVtbl->SetMaximumFrameLatency(d1, 1); slog("low latency: max frame latency 1 -> %08lx", h); d1->lpVtbl->Release(d1); }
    }
    if (cfg_ip && ctx && *ctx) {
      ip_install();
      *ctx = cw_wrap(*ctx);
      vt_hook(*(void ***)*dev, 40, (void *)h_GetImmCtx, (void **)&o_GetImmCtx);
      slog("in-between frames: recorder installed (game context %p, real %p)", *ctx, g_cw.inner);
    }
#if SAUD_DEV
    if (!cfg_ip && cfg_probe && ctx && *ctx) {
      px_install(*ctx);
      *ctx = cw_wrap(*ctx);
      vt_hook(*(void ***)*dev, 40, (void *)h_GetImmCtx, (void **)&o_GetImmCtx);
      slog("context wrapper: game now uses %p (real %p)", *ctx, g_cw.inner);
    }
#endif
    slog("D3D11CreateDevice flags %x -> %08lx, feature level %x; swap chain hook %s", fl, hr, ofl ? *ofl : 0, o_CreateSC ? "ready" : "MISSING");
  }
  return hr;
}

// ---------------------------------------------------------------------------------------------------------------
static void init(HMODULE self) {
  GetModuleFileNameA(self, g_dir, MAX_PATH); char *s = strrchr(g_dir, '\\'); if (s) *s = 0;
  sprintf_s(g_ini, MAX_PATH, "%s\\SAUD_WO3U.ini", g_dir);
  g_exe = GetModuleHandleA(NULL);
  IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)((BYTE *)g_exe + ((IMAGE_DOS_HEADER *)g_exe)->e_lfanew);
  g_exe_lo = (ULONG_PTR)g_exe; g_exe_hi = g_exe_lo + nt->OptionalHeader.SizeOfImage;
  LARGE_INTEGER f; QueryPerformanceFrequency(&f); g_qpf = (double)f.QuadPart; g_qpf_i = f.QuadPart;
  if (!ini_int("General", "Enabled", 1)) return;
  cfg_refreshfix = ini_int("Fixes", "RefreshRateFix", 1);
  cfg_limiter = ini_int("Fixes", "EfficientFrameLimiter", 1);
  cfg_fsrefresh = ini_int("Display", "FullscreenRefreshRate", -1);
  cfg_stats = ini_int("General", "LogStats", 1);
  cfg_vsyncpace = ini_int("Display", "VsyncLockedPacing", 1);
  cfg_lowlat = ini_int("Display", "LowLatency", 0);
  cfg_flip = ini_int("Display", "FlipModel", 1);
  cfg_borderless = ini_int("Display", "BorderlessFullscreen", 1);
  cfg_fps = ini_int("FrameRate", "FrameRateLimit", 60);
  if (cfg_fps != 30 && cfg_fps != 60 && cfg_fps != 120 && cfg_fps != 144 && cfg_fps != 240 && cfg_fps != 0) cfg_fps = 60;
  cfg_vsync = ini_int("Display", "VSync", 1); cfg_counter = ini_int("Display", "FpsCounter", 0); cfg_cnt_pos = ini_int("Display", "FpsCounterPosition", 1);
  if (cfg_fps > 120 || cfg_fps == 0) cfg_vsync = 0;   // 1.4.1: above 120 fps VSync is off (no display-refresh ceiling)
  { int ml = ini_int("Display", "MenuLanguage", 1);   // 1 English (default), 0 Windows language, 2 Arabic
    ov_arabic = ml == 2 || (ml == 0 && PRIMARYLANGID(GetUserDefaultUILanguage()) == LANG_ARABIC); }
  cfg_padprio = ini_int("Input", "ControllerPriority", 1); cfg_padprio_ms = ini_int("Input", "ControllerPriorityMs", 1500);
  if (cfg_padprio_ms < 100) cfg_padprio_ms = 100; if (cfg_padprio_ms > 10000) cfg_padprio_ms = 10000;
  cfg_ip = ini_int("FrameRate", "InBetweenFrames", 0);
  if (cfg_fps > 60 || cfg_fps == 0) cfg_ip = 1;   // above 60: generated in-between frames (engine installed at start-up)
  { DEVMODEA dm; memset(&dm, 0, sizeof dm); dm.dmSize = sizeof dm; if (EnumDisplaySettingsA(NULL, ENUM_CURRENT_SETTINGS, &dm)) g_desktop_hz = dm.dmDisplayFrequency; }
#if SAUD_DEV
  cfg_probe = ini_int("Dev", "Probe", 0); cfg_sandbox = ini_int("Dev", "Sandbox", 0); cfg_auto = ini_int("Dev", "Automation", 0);
#endif
#if SAUD_DEV
  sprintf_s(cfg_sandbox_dir, MAX_PATH, "%s\\SAUD_sandbox_documents", g_dir);
#endif
  InitializeCriticalSection(&g_logcs);
  char lp[MAX_PATH]; sprintf_s(lp, MAX_PATH, "%s\\SAUD_WO3U.log", g_dir);
  g_log = _fsopen(lp, "w", _SH_DENYWR);
  slog("SAUD WO3U Unlimited FPS Fix %s%s. RefreshRateFix %d EfficientFrameLimiter %d FullscreenRefreshRate %d", SAUD_VERSION,
       SAUD_DEV ? " (dev build)" : "", cfg_refreshfix, cfg_limiter, cfg_fsrefresh);
  if (cfg_sandbox || cfg_probe || cfg_auto) slog("dev: probe %d sandbox %d automation %d", cfg_probe, cfg_sandbox, cfg_auto);

  g_hrtimer = CreateWaitableTimerExW(NULL, NULL, CREATE_WAITABLE_TIMER_HIGH_RESOLUTION, TIMER_ALL_ACCESS);
  o_CreateDXGIFactory = iat_hook("dxgi.dll", "CreateDXGIFactory", 0, (void *)h_CreateDXGIFactory);
  o_D3D11CreateDevice = iat_hook("d3d11.dll", "D3D11CreateDevice", 0, (void *)h_D3D11CreateDevice);
  o_Dwm = iat_hook("dwmapi.dll", "DwmGetCompositionTimingInfo", 0, (void *)h_Dwm);
  o_Sleep = iat_hook("KERNEL32.dll", "Sleep", 0, (void *)h_Sleep);
#if SAUD_DEV
  if (cfg_sandbox) {
    o_RegOpenKeyExA = iat_hook("ADVAPI32.dll", "RegOpenKeyExA", 0, (void *)h_RegOpenKeyExA);
    o_RegCreateKeyExA = iat_hook("ADVAPI32.dll", "RegCreateKeyExA", 0, (void *)h_RegCreateKeyExA);
    o_SHGSFPA = iat_hook("SHELL32.dll", "SHGetSpecialFolderPathA", 0, (void *)h_SHGSFPA);
  }
  if (cfg_probe) {
    o_QPC = iat_hook("KERNEL32.dll", "QueryPerformanceCounter", 0, (void *)h_QPC);
    o_WFSO = iat_hook("KERNEL32.dll", "WaitForSingleObject", 0, (void *)h_WFSO);
  }
  if (cfg_auto) CreateThread(NULL, 0, auto_thread, NULL, 0, NULL);
#endif
  o_XGetState = iat_hook("XINPUT1_3.dll", NULL, 2, (void *)h_XGetState);                 // in-game menu: controller
  o_DI8Create = iat_hook("DINPUT8.dll", "DirectInput8Create", 0, (void *)h_DI8Create);   // in-game menu: keyboard
  if (cfg_padprio) o_GetCursorPos = iat_hook("USER32.dll", "GetCursorPos", 0, (void *)h_GetCursorPos);   // controller priority
  slog("input: controller priority %d (%d ms), GetCursorPos hook %d", cfg_padprio, cfg_padprio_ms, !!o_GetCursorPos);
  slog("hooks: d3d11 %d dxgi %d dwm %d sleep %d hrtimer %d", !!o_D3D11CreateDevice, !!o_CreateDXGIFactory, !!o_Dwm, !!o_Sleep, !!g_hrtimer);
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD r, LPVOID p) {
  if (r == DLL_PROCESS_ATTACH) {
    DisableThreadLibraryCalls(h); load_real_version();
    char e[MAX_PATH]; GetModuleFileNameA(NULL, e, MAX_PATH); const char *b = strrchr(e, '\\'); b = b ? b + 1 : e;
    if (!_stricmp(b, "WO3U.exe")) init(h);
  }
  return TRUE;
}
