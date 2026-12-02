/*
 * SAUD System UI -- port-extension lifecycle, game-window hook, window mode.
 *
 *   prepare()    host-only, before the guest exists: decide what the overlay owns, read the settings,
 *                register the HLE overrides (so they come before the HLE pack's).
 *   start()      the guest image is loaded: check the HLE table, start the UI thread.
 *   frame_poll() the backend's frame-clock thread, which created and pumps the game window: hook the
 *                window, publish its client rectangle, apply a window-mode request. Atomics and
 *                PostMessage only -- it never waits on the UI thread.
 *   stop()       process exit: save changed settings.
 */
#include "sysui.h"
#include "port_extension.h"

#include <windows.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>

namespace sysui {

Config g_cfg;
std::atomic<bool> g_capture{false};
std::atomic<bool> g_hold_release{false};
std::atomic<int> g_esc_start{0};
std::atomic<int> g_esc_pause_on{1};
std::atomic<void*> g_game_hwnd{nullptr};
std::atomic<void*> g_ui_hwnd{nullptr};
std::atomic<bool> g_exiting{false};

void log(const char* fmt, ...) {
    char b[1024];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(b, sizeof b, fmt, ap);
    va_end(ap);
    fprintf(stderr, "[saud-sysui] %s\n", b);
    fflush(stderr);
}

void ui_post(unsigned msg, uintptr_t wp, intptr_t lp) {
    HWND h = (HWND)g_ui_hwnd.load();
    if (h) PostMessageW(h, msg, (WPARAM)wp, (LPARAM)lp);
}

/* ---------------------------------------------------------------------------- shared rectangle */
static std::mutex s_rect_mu;
static GameRect s_rect;
static std::atomic<bool> s_borderless{false};
GameRect game_rect() {
    std::lock_guard<std::mutex> lk(s_rect_mu);
    return s_rect;
}
bool game_window_mode_borderless() { return s_borderless.load(); }

static std::mutex s_req_mu;
static std::atomic<bool> s_req_pending{false};
static WindowRequest s_req;
void request_window_mode(const WindowRequest& r) {
    {
        std::lock_guard<std::mutex> lk(s_req_mu);
        s_req = r;
    }
    s_req_pending.store(true);
}

/* ------------------------------------------------------------------------------- window hook */
static HWND s_hwnd = nullptr;
static WNDPROC s_orig = nullptr;
static LONG_PTR s_windowed_style = 0, s_windowed_exstyle = 0;
static bool s_have_windowed = false;
static int s_logical_w = 0, s_logical_h = 0;   // client size in the window's own coordinates
static bool s_esc_quit = false;                 // SF_ESC_QUIT=1: Esc keeps closing the game

static unsigned mods_now() {
    unsigned m = 0;
    if (GetKeyState(VK_CONTROL) < 0) m |= MOD_CTRL_BIT;
    if (GetKeyState(VK_SHIFT) < 0) m |= MOD_SHIFT_BIT;
    if (GetKeyState(VK_MENU) < 0) m |= MOD_ALT_BIT;
    return m;
}

static LRESULT CALLBACK game_proc(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    switch (m) {
    case WM_KEYDOWN:
    case WM_SYSKEYDOWN:
        if (wp == VK_F10) {   // F10 also enters the system-menu loop: eat it
            if (!(lp & (1 << 30))) ui_post(WM_SYSUI_TOGGLE);
            return 0;
        }
        if (g_capture.load()) {
            if (m == WM_SYSKEYDOWN && wp == VK_F4) break;   // Alt+F4 still closes the game
            ui_post(WM_SYSUI_KEY, wp, mods_now());
            return 0;
        }
        /* Esc = the game's own pause: the next pad reports carry START. The key itself is eaten, because
         * the SDK's D3D12 backend closes the game on Esc (n22 does only with SF_ESC_QUIT=1). With
         * SF_ESC_QUIT=1 the player asked for Esc to quit, so it is left alone. */
        if (m == WM_KEYDOWN && wp == VK_ESCAPE && g_esc_pause_on.load() && !s_esc_quit) {
            if (!(lp & (1 << 30))) g_esc_start.store(6);
            return 0;
        }
        break;
    case WM_KEYUP:
    case WM_SYSKEYUP:
        if (wp == VK_F10) return 0;
        if (g_capture.load() && !(m == WM_SYSKEYUP && wp == VK_F4)) return 0;
        break;
    case WM_CHAR:
    case WM_SYSCHAR:
    case WM_DEADCHAR:
        if (g_capture.load()) {
            if (m == WM_CHAR) ui_post(WM_SYSUI_CHAR, wp, 0);
            return 0;
        }
        break;
    case WM_ACTIVATE:
    case WM_ACTIVATEAPP:
        ui_post(WM_SYSUI_GAMEWND);
        break;
    case WM_NCDESTROY: {
        WNDPROC o = s_orig;
        SetWindowLongPtrW(h, GWLP_WNDPROC, (LONG_PTR)o);
        s_hwnd = nullptr;
        g_game_hwnd.store(nullptr);
        ui_post(WM_SYSUI_GAMEWND);
        return CallWindowProcW(o, h, m, wp, lp);
    }
    default:
        break;
    }
    return CallWindowProcW(s_orig, h, m, wp, lp);
}

struct FindCtx { HWND exact; HWND any; };
static BOOL CALLBACK find_cb(HWND h, LPARAM lp) {
    FindCtx* f = (FindCtx*)lp;
    wchar_t cls[64] = {0};
    GetClassNameW(h, cls, 63);
    if (!wcscmp(cls, L"ps3recomp_d3d12")) { f->exact = h; return FALSE; }
    if (!f->any && IsWindowVisible(h) && !GetWindow(h, GW_OWNER) && wcscmp(cls, L"IME") && wcsncmp(cls, L"MSCTF", 5)) {
        RECT r;
        GetClientRect(h, &r);
        if (r.right >= 320 && r.bottom >= 200) f->any = h;
    }
    return TRUE;
}

static void try_hook() {
    FindCtx f{nullptr, nullptr};
    EnumThreadWindows(GetCurrentThreadId(), find_cb, (LPARAM)&f);
    HWND h = f.exact ? f.exact : f.any;
    if (!h) return;
    s_orig = (WNDPROC)SetWindowLongPtrW(h, GWLP_WNDPROC, (LONG_PTR)game_proc);
    if (!s_orig) { log("could not hook the game window (error %lu)", GetLastError()); return; }
    s_hwnd = h;
    s_windowed_style = GetWindowLongPtrW(h, GWL_STYLE);
    s_windowed_exstyle = GetWindowLongPtrW(h, GWL_EXSTYLE);
    s_have_windowed = (s_windowed_style & WS_CAPTION) == WS_CAPTION;
    g_game_hwnd.store(h);
    wchar_t cls[64] = {0};
    GetClassNameW(h, cls, 63);
    log("game window hooked (%s, %s): F10 / Guide opens the Quick Menu", wide_to_utf8(cls).c_str(),
        s_have_windowed ? "windowed" : "popup");
}

static void publish_rect() {
    GameRect r;
    if (!IsIconic(s_hwnd)) {
        RECT c;
        GetClientRect(s_hwnd, &c);
        POINT a{0, 0}, b{c.right, c.bottom};
        ClientToScreen(s_hwnd, &a);
        ClientToScreen(s_hwnd, &b);
        s_logical_w = c.right;
        s_logical_h = c.bottom;
        /* the game window may be DPI-unaware: the overlay works in physical pixels */
        LogicalToPhysicalPointForPerMonitorDPI(s_hwnd, &a);
        LogicalToPhysicalPointForPerMonitorDPI(s_hwnd, &b);
        r.x = a.x; r.y = a.y; r.w = b.x - a.x; r.h = b.y - a.y;
    }
    bool changed;
    {
        std::lock_guard<std::mutex> lk(s_rect_mu);
        changed = r.x != s_rect.x || r.y != s_rect.y || r.w != s_rect.w || r.h != s_rect.h;
        s_rect = r;
    }
    if (changed) ui_post(WM_SYSUI_GAMEWND);
}

static void apply_window_request(const WindowRequest& q) {
    if (!s_hwnd) return;
    if (g_env_hidpi) { log("window mode: SF_HIDPI owns the window layout, not changed"); return; }
    HMONITOR mon = MonitorFromWindow(s_hwnd, MONITOR_DEFAULTTONEAREST);
    MONITORINFO mi{};
    mi.cbSize = sizeof mi;
    GetMonitorInfoW(mon, &mi);   // in this thread's (the window's) coordinates
    const LONG_PTR style = GetWindowLongPtrW(s_hwnd, GWL_STYLE);
    if (q.mode == 1) {
        if (!s_borderless.load() && (style & WS_CAPTION) == WS_CAPTION) {
            s_windowed_style = style;
            s_windowed_exstyle = GetWindowLongPtrW(s_hwnd, GWL_EXSTYLE);
            s_have_windowed = true;
        }
        SetWindowLongPtrW(s_hwnd, GWL_STYLE, (style & ~(LONG_PTR)WS_OVERLAPPEDWINDOW) | WS_POPUP | WS_VISIBLE);
        const RECT& m = mi.rcMonitor;
        SetWindowPos(s_hwnd, HWND_TOP, m.left, m.top, m.right - m.left, m.bottom - m.top,
                     SWP_FRAMECHANGED | SWP_NOOWNERZORDER | SWP_SHOWWINDOW);
        s_borderless.store(true);
        log("window mode: borderless %ldx%ld", m.right - m.left, m.bottom - m.top);
    } else {
        LONG_PTR ws = s_have_windowed ? s_windowed_style : ((style & ~(LONG_PTR)WS_POPUP) | WS_OVERLAPPEDWINDOW);
        LONG_PTR wex = s_have_windowed ? s_windowed_exstyle : GetWindowLongPtrW(s_hwnd, GWL_EXSTYLE);
        ws |= WS_VISIBLE;
        /* requested size is physical; convert with this window's own logical/physical ratio */
        GameRect pr = game_rect();
        int cw = q.w, ch = q.h;
        if (pr.w > 0 && pr.h > 0 && s_logical_w > 0 && s_logical_h > 0) {
            cw = MulDiv(q.w, s_logical_w, pr.w);
            ch = MulDiv(q.h, s_logical_h, pr.h);
        }
        RECT wr{0, 0, cw, ch};
        AdjustWindowRectEx(&wr, (DWORD)ws, FALSE, (DWORD)wex);
        const int ww = wr.right - wr.left, wh = wr.bottom - wr.top;
        const RECT& wa = mi.rcWork;
        int x = wa.left + ((wa.right - wa.left) - ww) / 2, y = wa.top + ((wa.bottom - wa.top) - wh) / 2;
        if (x < wa.left) x = wa.left;
        if (y < wa.top) y = wa.top;
        SetWindowLongPtrW(s_hwnd, GWL_STYLE, ws);
        SetWindowLongPtrW(s_hwnd, GWL_EXSTYLE, wex);
        SetWindowPos(s_hwnd, HWND_TOP, x, y, ww, wh, SWP_FRAMECHANGED | SWP_NOOWNERZORDER | SWP_SHOWWINDOW);
        s_borderless.store(false);
        log("window mode: windowed, client %dx%d", q.w, q.h);
    }
    publish_rect();
}

/* ------------------------------------------------------------------------------- lifecycle */
static void ext_prepare(const char* /*elf*/) {
    g_cfg = decide_config([](const char* n) -> const char* { return getenv(n); });
    if (!g_cfg.enabled) {
        log("%s", g_cfg.why.c_str());
        return;
    }
    log("on: %s", g_cfg.why.c_str());
    const char* eq = getenv("SF_ESC_QUIT");
    s_esc_quit = eq && atoi(eq) != 0;
    settings_load_and_apply_env();
    hle_register_overrides();
}

static void ext_start(const char* /*elf*/) {
    if (!g_cfg.enabled) return;
    hle_check_table();
    ui_start();
}

static unsigned s_poll_n = 0;
static void ext_frame_poll() {
    if (!g_cfg.enabled) return;
    s_poll_n++;
    if (!s_hwnd) {
        if (s_poll_n % 15 == 1) try_hook();
        if (!s_hwnd) return;
    }
    publish_rect();
    if (s_req_pending.exchange(false)) {
        WindowRequest q;
        {
            std::lock_guard<std::mutex> lk(s_req_mu);
            q = s_req;
        }
        apply_window_request(q);
    }
}

static void ext_stop() {
    if (!g_cfg.enabled) return;
    g_exiting.store(true);
    if (g_cfg.settings_on && g_settings != g_settings_saved) settings_save(nullptr);
}

namespace {
struct Registrar {
    Registrar() {
        static const PortExtensionCallbacks cb = {ext_prepare, ext_start, ext_frame_poll, ext_stop};
        if (port_extension_register(&cb) != 0) fprintf(stderr, "[saud-sysui] could not register the port extension\n");
    }
} s_registrar;
}  // namespace

}  // namespace sysui
