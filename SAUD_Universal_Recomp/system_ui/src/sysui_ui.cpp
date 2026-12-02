/*
 * SAUD System UI -- the UI thread: overlay windows, screens and input routing.
 *
 * Windows (all owned by this thread, none has an owner window, none ever takes focus):
 *   panel  the menu / dialog / keyboard, drawn into a memory DIB and copied in one BitBlt
 *   dim    a black, 55% alpha layer over the game's client area behind the panel
 *   toast  the click-through trophy notification
 * The game window keeps the keyboard focus; its subclass forwards keys here while an overlay takes
 * input (g_capture), and the pad wrapper holds the game's pad neutral meanwhile. Controllers are
 * polled here (16 ms while open, 100 ms for the Guide/PS button while closed).
 * Opening and closing is a ShowWindow: no animation, no fade, no wait.
 */
#include "sysui.h"
#include "sysui_draw.h"

#include <windows.h>
#include <shellapi.h>
#include <objbase.h>
#include <algorithm>
#include <cstdlib>
#include <deque>
#include <string.h>
#include <thread>

extern "C" void ps3_host_quit(const char* why);   // libs/system/cellSysutil.c

namespace sysui {
using namespace gfx;

enum Screen { S_NONE, S_MENU, S_SETTINGS, S_SAVES, S_EXIT, S_EXITING, S_MSG, S_NOTICE, S_OSK };
enum Act { A_NONE, A_UP, A_DOWN, A_LEFT, A_RIGHT, A_OK, A_BACK, A_X, A_Y, A_START, A_LB, A_RB };
enum Dev { DEV_KEYS, DEV_XBOX, DEV_PS };
enum { T_PAD = 1, T_SLOW = 2, T_EXIT = 3 };
enum { BTN_YES = 1, BTN_NO = 2, BTN_ESCAPE = 3 };

/* hit ids */
enum { H_ROW = 0, H_BUTTON = 100, H_FOOT = 150, H_DEC = 200, H_INC = 300, H_KEY = 1000 };

struct Hit { RECT r; int id; };

static struct UiState {
    HWND panel = nullptr, dim = nullptr, toast = nullptr;
    std::vector<Screen> menu;   // menu pages, last = shown
    bool menu_above = false;    // menu opened over a dialog
    MsgState msg;
    OskState osk;
    uint64_t msg_serial = ~0ull, osk_serial = ~0ull;
    int focus[9] = {0};
    int osk_row = 1, osk_col = 0;
    bool osk_shift = false;
    std::vector<Hit> hits;
    std::wstring status;
    ULONGLONG status_until = 0;
    std::vector<SaveEntry> saves;
    std::wstring saves_dir, saves_note;
    int saves_first = 0;
    Dev dev = DEV_KEYS;
    int last_family = PAD_NONE;   // device used last: PAD_NONE = keyboard / mouse
    bool any_input = false;       // anything used yet (else Automatic follows the connected controller)
    int connected = PAD_NONE;     // controller family connected now (pads_read)
    bool connected_seen = false;
    bool capture = false;
    bool suspended = false;     // the game is not in front: overlay hidden, state kept
    Screen shown = S_NONE;
    RECT panel_rc{0, 0, 0, 0};
    double s = 1.0;
    uint32_t pad_prev = 0, rep_btn = 0;
    ULONGLONG rep_next = 0;
    int pad_interval = 0;
    std::deque<Toast> toasts;
    Toast toast_cur;
    bool toast_on = false;
    ULONGLONG toast_until = 0;
    bool caret_on = true;
    unsigned slow_ticks = 0;
    bool audio_pending = false;
    bool audio_none = false;
    bool rect_seen = false;
    std::wstring title, title_id;
    std::vector<std::pair<int, int>> sizes;
} U;

static bool process_in_front() {
    HWND f = GetForegroundWindow();
    if (!f) return false;
    DWORD pid = 0;
    GetWindowThreadProcessId(f, &pid);
    return pid == GetCurrentProcessId();
}

/* ------------------------------------------------------------------------------- screen logic */
static Screen top_screen() {
    if (!U.menu.empty() && U.menu.back() == S_EXITING) return S_EXITING;
    const bool dlg = U.osk.visible || U.msg.visible;
    if (!U.menu.empty() && (!dlg || U.menu_above)) return U.menu.back();
    if (U.osk.visible) return S_OSK;
    if (U.msg.visible) return U.msg.waiting ? S_MSG : S_NOTICE;
    return S_NONE;
}
static bool takes_input(Screen s) { return s != S_NONE && s != S_NOTICE; }
static bool dims(Screen s) {
    if (s == S_OSK) return U.osk.dimmer;
    if (s == S_MSG || s == S_NOTICE) return !(U.msg.type & 0x4);   // BG_INVISIBLE
    return s != S_NONE;
}

static void set_status(const std::wstring& t) {
    U.status = t;
    U.status_until = GetTickCount64() + 4000;
}

static void apply_volume() {
    const int n = audio_set_volume(g_settings.volume);
    U.audio_pending = n == 0;
    U.audio_none = n == 0;
}

static void save_settings_if_changed() {
    if (g_settings == g_settings_saved) return;
    std::wstring err;
    if (!g_cfg.settings_on) { set_status(L"Applied for this session (saving is off: SAUD_SETTINGS_OFF)"); return; }
    if (settings_save(&err)) set_status(L"Settings saved");
    else set_status(err);
}

static void build_sizes() {
    U.sizes.clear();
    static const int list[][2] = {{1280, 720}, {1600, 900}, {1920, 1080}, {2560, 1440}, {3840, 2160}};
    int mw = 1 << 30, mh = 1 << 30;
    HWND g = (HWND)g_game_hwnd.load();
    if (g) {
        MONITORINFO mi{};
        mi.cbSize = sizeof mi;
        if (GetMonitorInfoW(MonitorFromWindow(g, MONITOR_DEFAULTTONEAREST), &mi)) {
            mw = mi.rcWork.right - mi.rcWork.left;
            mh = mi.rcWork.bottom - mi.rcWork.top;
        }
    }
    for (auto& l : list)
        if (l[0] <= mw && l[1] <= mh) U.sizes.push_back({l[0], l[1]});
    if (U.sizes.empty()) U.sizes.push_back({1280, 720});
    bool have = false;
    for (auto& z : U.sizes) if (z.first == g_settings.window_w && z.second == g_settings.window_h) have = true;
    if (!have) U.sizes.push_back({g_settings.window_w, g_settings.window_h});
    std::sort(U.sizes.begin(), U.sizes.end());
}

/* ------------------------------------------------------------------------------------- layout */
static GameRect area() {
    GameRect r = game_rect();
    if (r.w <= 0 || r.h <= 0) {
        RECT w;
        SystemParametersInfoW(SPI_GETWORKAREA, 0, &w, 0);
        r.x = w.left; r.y = w.top; r.w = w.right - w.left; r.h = w.bottom - w.top;
    }
    return r;
}

static SIZE design_size(Screen s, HDC dc) {
    switch (s) {
    case S_MENU: return {520, 410};
    case S_SETTINGS: return {800, 696};
    case S_SAVES: return {860, 580};
    case S_EXIT: return {640, 250};
    case S_EXITING: return {420, 140};
    case S_OSK: return {900, 476};
    case S_MSG:
    case S_NOTICE: {
        Painter p;
        p.dc = dc;
        p.s = 1.0;
        int h = p.wrapped_height(U.msg.text.empty() ? L" " : U.msg.text, font(20, FW_NORMAL, F_UI), 640 - 96);
        if (h > 420) h = 420;
        int total = 64 + h + 28;
        if (U.msg.bars) total += U.msg.bars * 64;
        if (s == S_MSG) total += 64;
        return {640, total < 180 ? 180 : total};
    }
    default: return {0, 0};
    }
}

static void place_windows() {
    const Screen top = top_screen();
    const GameRect a = area();
    U.s = std::min(a.h / 720.0, a.w / 1280.0);
    if (U.s < 0.5) U.s = 0.5;
    HDC sdc = GetDC(nullptr);
    SIZE d = design_size(top, sdc);
    ReleaseDC(nullptr, sdc);
    const int w = (int)(d.cx * U.s + 0.5), h = (int)(d.cy * U.s + 0.5);
    U.panel_rc = {a.x + (a.w - w) / 2, a.y + (a.h - h) / 2, 0, 0};
    U.panel_rc.right = U.panel_rc.left + w;
    U.panel_rc.bottom = U.panel_rc.top + h;
    if (top == S_NOTICE && !dims(top)) {   // a notice without backdrop sits low, out of the way
        const int y = a.y + a.h - h - (int)(48 * U.s);
        U.panel_rc.top = y;
        U.panel_rc.bottom = y + h;
    }
}

static void update_pad_timer() {
    const int want = (U.capture && !U.suspended) ? 16 : 100;
    if (want != U.pad_interval) {
        SetTimer(U.panel, T_PAD, (UINT)want, nullptr);
        U.pad_interval = want;
    }
}

/* Show, move or hide the overlay for the current state. Called after every change. */
static void refresh() {
    const Screen top = top_screen();
    const bool cap = takes_input(top);
    if (cap != U.capture) {
        U.capture = cap;
        g_capture.store(cap);
        if (!cap) hold_until_release();   // the game gets its pad back once the buttons are up
        U.pad_prev = pads_read().buttons;   // a held button does not count as a press
        U.rep_btn = 0;
    }
    if (top != U.shown) {
        static const char* const names[] = {"none (game)", "Quick Menu", "Settings", "Saves", "Exit Game confirm",
                                            "Exiting", "message dialog", "notice", "keyboard dialog"};
        log("screen: %s", names[top]);
        U.shown = top;
        U.hits.clear();
        U.pad_prev = pads_read().buttons;
    }
    const bool in_front = process_in_front();
    HWND g = (HWND)g_game_hwnd.load();
    U.suspended = top != S_NONE && (!in_front || (g && IsIconic(g)));
    if (top == S_NONE || U.suspended) {
        ShowWindow(U.panel, SW_HIDE);
        ShowWindow(U.dim, SW_HIDE);
    } else {
        place_windows();
        if (dims(top)) {
            const GameRect a = area();
            SetWindowPos(U.dim, HWND_TOPMOST, a.x, a.y, a.w, a.h, SWP_NOACTIVATE | SWP_SHOWWINDOW);
        } else {
            ShowWindow(U.dim, SW_HIDE);
        }
        SetWindowPos(U.panel, HWND_TOPMOST, U.panel_rc.left, U.panel_rc.top, U.panel_rc.right - U.panel_rc.left,
                     U.panel_rc.bottom - U.panel_rc.top, SWP_NOACTIVATE | SWP_SHOWWINDOW);
        InvalidateRect(U.panel, nullptr, FALSE);
    }
    update_pad_timer();
}

static void pull_dialogs() {
    bool msg_new = false, osk_new = false;
    {
        std::lock_guard<std::mutex> lk(g_dlg_mu);
        if (g_msg.serial != U.msg_serial) {
            msg_new = g_msg.visible && (!U.msg.visible || g_msg.text != U.msg.text || g_msg.type != U.msg.type || g_msg.waiting != U.msg.waiting);
            U.msg = g_msg;
            U.msg_serial = g_msg.serial;
        }
        if (g_osk.serial != U.osk_serial) {
            osk_new = g_osk.visible && !U.osk.visible;
            U.osk = g_osk;
            U.osk_serial = g_osk.serial;
        }
    }
    if (msg_new && U.msg.waiting) {
        U.focus[S_MSG] = (U.msg.type & 0x100) ? 1 : 0;   // DEFAULT_CURSOR_NO
        U.menu_above = false;
    }
    if (osk_new) {
        U.osk_row = U.osk.edit.digits_only ? 0 : 1;
        U.osk_col = 0;
        U.osk_shift = false;
        U.menu_above = false;
        U.caret_on = true;
    }
}

/* ----------------------------------------------------------------------------------- glyphs */
static std::wstring glyph(Act a) {
    if (U.dev == DEV_XBOX) {
        switch (a) {
        case A_OK: return L"Ⓐ"; case A_BACK: return L"Ⓑ"; case A_X: return L"Ⓧ"; case A_Y: return L"Ⓨ";
        case A_START: return L"☰"; case A_LB: return L"LB"; case A_RB: return L"RB";
        case A_LEFT: case A_RIGHT: return L"◀▶"; default: return L"▲▼";
        }
    }
    if (U.dev == DEV_PS) {
        switch (a) {
        case A_OK: return L"✕"; case A_BACK: return L"○"; case A_X: return L"□"; case A_Y: return L"△";
        case A_START: return L"START"; case A_LB: return L"L1"; case A_RB: return L"R1";
        case A_LEFT: case A_RIGHT: return L"◀▶"; default: return L"▲▼";
        }
    }
    switch (a) {
    case A_OK: return L"Enter"; case A_BACK: return L"Esc"; case A_X: return U.shown == S_OSK ? L"Backspace" : L"O";
    case A_Y: return L"Space"; case A_START: return L"Enter"; case A_LB: return L"←"; case A_RB: return L"→";
    case A_LEFT: case A_RIGHT: return L"←→"; default: return L"↑↓";
    }
}

static void footer(const Painter& p, const RECT& pr, const std::vector<std::pair<Act, std::wstring>>& items) {
    const int y = pr.bottom - p.px(46), h = p.px(26);
    int x = pr.left + p.px(36);
    HFONT gf = p.f(16, FW_SEMIBOLD, U.dev == DEV_KEYS ? F_UI : F_SYMBOL), lf = p.f(15, FW_NORMAL);
    RECT line{pr.left + p.px(24), y - p.px(10), pr.right - p.px(24), y - p.px(9)};
    p.fill(line, C_INNER);
    for (auto& it : items) {
        const std::wstring g = glyph(it.first);
        const int gw = p.width_of(g, gf) + (U.dev == DEV_KEYS ? p.px(12) : 0);
        RECT gr{x, y, x + gw, y + h};
        if (U.dev == DEV_KEYS) {
            p.fill(gr, C_KEY);
            p.frame(gr, C_INNER, 1);
        }
        p.text(g, gr, C_GOLD, gf, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        x += gw + p.px(8);
        const int lw = p.width_of(it.second, lf);
        RECT lr{x, y, x + lw + 2, y + h};
        p.text(it.second, lr, C_SUB, lf, DT_LEFT | DT_VCENTER | DT_SINGLELINE);
        if (it.first != A_UP && it.first != A_LEFT) {   // a hint is also a button for the mouse
            RECT hr{gr.left, y, lr.right, y + h};
            U.hits.push_back({hr, H_FOOT + (int)it.first});
        }
        x += lw + p.px(26);
    }
    if (!U.status.empty() && GetTickCount64() < U.status_until) {
        RECT sr{pr.left + p.px(36), y - p.px(40), pr.right - p.px(36), y - p.px(14)};
        p.text(U.status, sr, C_CREAM, p.f(15, FW_SEMIBOLD), DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
    }
}

static void header(const Painter& p, const RECT& pr, const std::wstring& title, const std::wstring& sub) {
    RECT t{pr.left + p.px(36), pr.top + p.px(26), pr.right - p.px(36), pr.top + p.px(62)};
    p.text(title, t, C_GOLD, p.f(26, FW_BOLD, F_SERIF), DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
    if (!sub.empty()) {
        RECT s{pr.left + p.px(36), pr.top + p.px(62), pr.right - p.px(36), pr.top + p.px(84)};
        p.text(sub, s, C_HINT, p.f(14, FW_NORMAL), DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_PATH_ELLIPSIS);
    }
    RECT line{pr.left + p.px(24), pr.top + p.px(92), pr.right - p.px(24), pr.top + p.px(93)};
    p.fill(line, C_INNER);
}

/* --------------------------------------------------------------------------------- settings */
struct SettingRow { int id; std::wstring label, value, note; bool enabled; };
enum RowId { R_MODE, R_SIZE, R_RSCALE, R_VSYNC, R_FPS, R_HDR, R_VOLUME, R_PROMPTS, R_ESC, R_TROPHY };

static const wchar_t* prompts_label(int p) {
    switch (p) {
    case PROMPTS_PLAYSTATION: return L"PlayStation";
    case PROMPTS_XBOX: return L"Xbox";
    case PROMPTS_KEYBOARD: return L"Keyboard & Mouse";
    default: return L"Automatic";
    }
}
static const wchar_t* dev_label(Dev d) {
    return d == DEV_PS ? L"PlayStation" : (d == DEV_XBOX ? L"Xbox" : L"Keyboard & Mouse");
}
static std::wstring rscale_label(int n) {
    return n <= 1 ? std::wstring(L"Original (1x)") : std::to_wstring(n) + L"x native";
}

static std::vector<SettingRow> settings_rows() {
    const Settings& s = g_settings;
    std::vector<SettingRow> r;
    const bool bl = s.display_mode == 1;
    const wchar_t* hidpi_note = g_hidpi_by_scale ? L"Sharp fullscreen is used while Render resolution is above 1x"
                                                 : L"Set by the launcher (SF_HIDPI)";
    r.push_back({R_MODE, L"Display mode", g_env_hidpi ? L"Sharp fullscreen" : (bl ? L"Borderless fullscreen" : L"Windowed"),
                 g_env_hidpi ? hidpi_note : L"", !g_env_hidpi});
    r.push_back({R_SIZE, L"Window size", std::to_wstring(s.window_w) + L" × " + std::to_wstring(s.window_h),
                 g_env_hidpi ? hidpi_note : (bl ? L"Used in windowed mode" : L""), !g_env_hidpi && !bl});
    std::wstring rn;
    if (g_env_rscale_locked) rn = L"Set by the launcher (SF_HIDPI / SF_RENDER_SCALE)";
    else if (s.render_scale != g_render_scale_boot) rn = L"Applies at next launch (sharp fullscreen; lowered to fit your monitor)";
    else rn = s.render_scale > 1 ? L"Active: the game renders natively at this scale (capped by monitor size)"
                                  : L"Native render scale; above 1x the game uses sharp fullscreen";
    r.push_back({R_RSCALE, L"Render resolution", rscale_label(s.render_scale), rn, !g_env_rscale_locked});
    r.push_back({R_VSYNC, L"VSync", s.vsync ? L"On" : L"Off", g_env_vsync_locked ? L"Set by the launcher (D3D12_VSYNC)" : L"Applies at next launch", !g_env_vsync_locked});
    r.push_back({R_FPS, L"Frame-rate cap", s.fps_cap == 0 ? L"Unlimited" : std::to_wstring(s.fps_cap) + L" FPS",
                 g_env_fps_locked ? L"Set by the launcher (FPS_CAP)" : L"Applies at next launch", !g_env_fps_locked});
    /* information only, never a switch: this build's renderer has no HDR output path */
    r.push_back({R_HDR, L"HDR", L"Not available",
                 L"This renderer outputs SDR (8-bit swap chain); HDR10 needs the HDR backend", false});
    r.push_back({R_VOLUME, L"Master volume", std::to_wstring(s.volume) + L"%", U.audio_none ? L"Applies once the game plays sound" : L"", true});
    std::wstring pn = s.prompts == PROMPTS_AUTO ? std::wstring(L"Now: ") + dev_label(U.dev) + L" (follows the device you use)"
                                                : std::wstring(L"Always this style");
    pn += L" · menus and dialogs of this overlay";
    r.push_back({R_PROMPTS, L"Button prompts", prompts_label(s.prompts), pn, true});
    r.push_back({R_ESC, L"Esc key pauses the game", s.esc_pause ? L"On" : L"Off", L"Esc presses START while this menu is closed", true});
    r.push_back({R_TROPHY, L"Trophy notifications", s.trophy_toasts ? L"On" : L"Off", L"", true});
    return r;
}

static void update_dev();

static void change_setting(int row, int dir) {
    Settings& s = g_settings;
    const std::vector<SettingRow> before = settings_rows();
    if (row < 0 || row >= (int)before.size() || !before[row].enabled) return;
    const int id = before[row].id;
    switch (id) {
    case R_MODE:
        if (g_env_hidpi) return;
        s.display_mode = s.display_mode ? 0 : 1;
        request_window_mode({s.display_mode, s.window_w, s.window_h});
        break;
    case R_SIZE: {
        if (g_env_hidpi || s.display_mode) return;
        build_sizes();
        int i = 0;
        for (int k = 0; k < (int)U.sizes.size(); k++)
            if (U.sizes[k].first == s.window_w && U.sizes[k].second == s.window_h) i = k;
        i = (i + dir + (int)U.sizes.size()) % (int)U.sizes.size();
        s.window_w = U.sizes[i].first;
        s.window_h = U.sizes[i].second;
        request_window_mode({0, s.window_w, s.window_h});
        break;
    }
    case R_RSCALE:
        if (g_env_rscale_locked) return;
        s.render_scale = (s.render_scale - 1 + dir + 4) % 4 + 1;   // 1..4, the backend's [sf-rscale] range
        break;
    case R_VSYNC:
        if (g_env_vsync_locked) return;
        s.vsync = !s.vsync;
        break;
    case R_FPS: {
        if (g_env_fps_locked) return;
        static const int caps[] = {30, 60, 0};
        int i = 1;
        for (int k = 0; k < 3; k++) if (caps[k] == s.fps_cap) i = k;
        s.fps_cap = caps[(i + dir + 3) % 3];
        break;
    }
    case R_HDR:
        return;
    case R_VOLUME:
        s.volume = std::max(0, std::min(100, s.volume + dir * 5));
        apply_volume();
        break;
    case R_PROMPTS:
        s.prompts = (s.prompts + dir + PROMPTS_COUNT) % PROMPTS_COUNT;
        update_dev();
        break;
    case R_ESC:
        s.esc_pause = !s.esc_pause;
        g_esc_pause_on.store(s.esc_pause);
        break;
    case R_TROPHY:
        s.trophy_toasts = !s.trophy_toasts;
        break;
    }
    const std::vector<SettingRow> rows = settings_rows();
    if (row >= 0 && row < (int)rows.size())
        log("settings: %s = %s", wide_to_utf8(rows[row].label).c_str(), wide_to_utf8(rows[row].value).c_str());
}

/* ------------------------------------------------------------------------------------ paint */
static void add_hit(const RECT& r, int id) { U.hits.push_back({r, id}); }

static void paint_menu(const Painter& p, const RECT& pr) {
    header(p, pr, U.title, U.title_id.empty() ? L"Quick Menu" : U.title_id + L"  ·  Quick Menu");
    static const wchar_t* const items[] = {L"Resume Game", L"Settings", L"Saves", L"Exit Game"};
    for (int i = 0; i < 4; i++) {
        RECT r{pr.left + p.px(36), pr.top + p.px(112 + i * 54), pr.right - p.px(36), pr.top + p.px(112 + i * 54 + 44)};
        const bool f = U.focus[S_MENU] == i;
        p.row(r, f);
        RECT t{r.left + p.px(20), r.top, r.right - p.px(20), r.bottom};
        p.text(items[i], t, f ? C_CREAM : C_SUB, p.f(20, FW_SEMIBOLD, F_SERIF), DT_LEFT | DT_VCENTER | DT_SINGLELINE);
        add_hit(r, H_ROW + i);
    }
    footer(p, pr, {{A_OK, L"Select"}, {A_BACK, L"Close"}});
}

static void paint_settings(const Painter& p, const RECT& pr) {
    header(p, pr, L"Settings", g_cfg.settings_on ? settings_path() : std::wstring(L"Not saved: SAUD_SETTINGS_OFF is set"));
    const auto rows = settings_rows();
    for (int i = 0; i < (int)rows.size(); i++) {
        RECT r{pr.left + p.px(36), pr.top + p.px(104 + i * 50), pr.right - p.px(36), pr.top + p.px(104 + i * 50 + 45)};
        const bool f = U.focus[S_SETTINGS] == i;
        p.row(r, f, true);
        add_hit(r, H_ROW + i);
        const COLORREF lc = rows[i].enabled ? (f ? C_CREAM : C_SUB) : C_GREY;
        RECT l{r.left + p.px(18), r.top + p.px(4), r.left + p.px(360), r.top + p.px(28)};
        p.text(rows[i].label, l, lc, p.f(18, FW_SEMIBOLD, F_SERIF), DT_LEFT | DT_VCENTER | DT_SINGLELINE);
        if (!rows[i].note.empty()) {
            RECT n{r.left + p.px(18), r.top + p.px(26), r.right - p.px(18), r.bottom - p.px(2)};
            p.text(rows[i].note, n, C_HINT, p.f(13, FW_NORMAL), DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
        }
        /* value with arrows */
        RECT dec{r.right - p.px(300), r.top + p.px(8), r.right - p.px(272), r.top + p.px(30)};
        RECT inc{r.right - p.px(46), r.top + p.px(8), r.right - p.px(18), r.top + p.px(30)};
        RECT v{dec.right, r.top + p.px(4), inc.left, r.top + p.px(32)};
        const COLORREF vc = rows[i].enabled ? C_CREAM : C_GREY;
        if (rows[i].id == R_VOLUME) {   // volume bar
            RECT bar{v.left + p.px(8), v.top + p.px(11), v.right - p.px(64), v.top + p.px(17)};
            p.fill(bar, C_FIELD);
            RECT fillr = bar;
            fillr.right = bar.left + (bar.right - bar.left) * g_settings.volume / 100;
            p.fill(fillr, C_GOLD);
            RECT pct{v.right - p.px(60), v.top, v.right, v.bottom};
            p.text(rows[i].value, pct, vc, p.f(16, FW_SEMIBOLD), DT_RIGHT | DT_VCENTER | DT_SINGLELINE);
        } else {
            p.text(rows[i].value, v, vc, p.f(17, FW_SEMIBOLD), DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
        }
        if (rows[i].enabled) {
            HFONT af = p.f(14, FW_NORMAL, F_SYMBOL);
            p.text(L"◀", dec, f ? C_GOLD : C_INNER, af, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
            p.text(L"▶", inc, f ? C_GOLD : C_INNER, af, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
            add_hit(dec, H_DEC + i);
            add_hit(inc, H_INC + i);
        }
    }
    footer(p, pr, {{A_LEFT, L"Change"}, {A_BACK, L"Back"}});
}

static std::wstring fmt_size(uint64_t b) {
    wchar_t t[32];
    if (b >= (1ull << 20)) swprintf(t, 32, L"%.1f MB", b / 1048576.0);
    else swprintf(t, 32, L"%.0f KB", b / 1024.0 + 0.5);
    return t;
}
static std::wstring fmt_time(uint64_t ft) {
    FILETIME f{(DWORD)ft, (DWORD)(ft >> 32)}, lf;
    SYSTEMTIME st;
    FileTimeToLocalFileTime(&f, &lf);
    FileTimeToSystemTime(&lf, &st);
    wchar_t t[40];
    swprintf(t, 40, L"%04u-%02u-%02u  %02u:%02u", st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute);
    return t;
}

static void paint_saves(const Painter& p, const RECT& pr) {
    header(p, pr, L"Saves", U.saves_dir);
    const int top = pr.top + p.px(108), row_h = p.px(72), gap = p.px(8);
    const int avail = (pr.bottom - p.px(100)) - top;
    const int visible = std::max(1, avail / (row_h + gap));
    if (U.saves.empty()) {
        RECT t{pr.left + p.px(36), top + p.px(20), pr.right - p.px(36), top + p.px(60)};
        p.text(L"No saves yet. The game's saves appear here once it has saved.", t, C_SUB, p.f(18, FW_NORMAL, F_SERIF), DT_LEFT | DT_VCENTER | DT_SINGLELINE);
        footer(p, pr, {{A_X, L"Open folder"}, {A_BACK, L"Back"}});
        return;
    }
    int& f = U.focus[S_SAVES];
    if (f >= (int)U.saves.size()) f = (int)U.saves.size() - 1;
    if (f < U.saves_first) U.saves_first = f;
    if (f >= U.saves_first + visible) U.saves_first = f - visible + 1;
    for (int k = 0; k < visible && U.saves_first + k < (int)U.saves.size(); k++) {
        const int i = U.saves_first + k;
        const SaveEntry& e = U.saves[i];
        RECT r{pr.left + p.px(36), top + k * (row_h + gap), pr.right - p.px(36), top + k * (row_h + gap) + row_h};
        p.row(r, f == i);
        const int iw = p.px(104), ih = p.px(57);
        RECT ir{r.left + p.px(8), r.top + (row_h - ih) / 2, r.left + p.px(8) + iw, r.top + (row_h - ih) / 2 + ih};
        HBITMAP icon = (HBITMAP)saves_icon(e.icon, iw, ih);
        if (icon) p.bitmap(icon, ir.left, ir.top, iw, ih);
        else { p.fill(ir, C_FIELD); p.frame(ir, C_INNER, 1); }
        const int tx = ir.right + p.px(16), right = r.right - p.px(16);
        RECT tr{tx, r.top + p.px(6), right - p.px(190), r.top + p.px(32)};
        p.text(e.title.empty() ? e.dir : e.title, tr, f == i ? C_CREAM : C_SUB, p.f(18, FW_SEMIBOLD, F_UI), DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
        std::wstring line = e.subtitle;
        if (!e.detail.empty()) {
            std::wstring d = e.detail;
            for (auto& ch : d) if (ch == L'\n' || ch == L'\r') ch = L' ';
            line += (line.empty() ? L"" : L"  ·  ") + d;
        }
        if (line.empty()) line = e.dir;
        RECT sr{tx, r.top + p.px(34), right - p.px(190), r.bottom - p.px(8)};
        p.text(line, sr, C_HINT, p.f(14, FW_NORMAL), DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
        RECT dr{right - p.px(186), r.top + p.px(6), right, r.top + p.px(32)};
        p.text(fmt_time(e.mtime), dr, C_SUB, p.f(14, FW_NORMAL), DT_RIGHT | DT_VCENTER | DT_SINGLELINE);
        RECT zr{right - p.px(186), r.top + p.px(34), right, r.bottom - p.px(8)};
        p.text(fmt_size(e.bytes) + L"  ·  " + e.dir, zr, C_HINT, p.f(13, FW_NORMAL), DT_RIGHT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
        add_hit(r, H_ROW + i);
    }
    footer(p, pr, {{A_OK, L"Back up"}, {A_X, L"Open folder"}, {A_UP, L"Choose"}, {A_BACK, L"Back"}});
}

static void paint_buttons(const Painter& p, const RECT& area_r, const std::vector<std::wstring>& labels, int focus) {
    const int bw = p.px(170), bh = p.px(42), gap = p.px(20);
    const int total = (int)labels.size() * bw + ((int)labels.size() - 1) * gap;
    int x = area_r.left + ((area_r.right - area_r.left) - total) / 2;
    for (int i = 0; i < (int)labels.size(); i++) {
        RECT b{x, area_r.top, x + bw, area_r.top + bh};
        p.row(b, focus == i);
        if (focus != i) p.frame(b, C_INNER, 1);
        p.text(labels[i], b, focus == i ? C_CREAM : C_SUB, p.f(18, FW_SEMIBOLD, F_SERIF), DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        add_hit(b, H_BUTTON + i);
        x += bw + gap;
    }
}

static void paint_exit(const Painter& p, const RECT& pr) {
    header(p, pr, L"Exit Game", L"");
    RECT t{pr.left + p.px(36), pr.top + p.px(104), pr.right - p.px(36), pr.top + p.px(150)};
    p.text(L"Quit to the desktop? Progress since your last save will be lost.", t, C_CREAM, p.f(18, FW_NORMAL, F_UI), DT_LEFT | DT_WORDBREAK);
    RECT b{pr.left, pr.top + p.px(164), pr.right, pr.top + p.px(210)};
    paint_buttons(p, b, {L"Back", L"Exit Game"}, U.focus[S_EXIT]);
}

static void paint_exiting(const Painter& p, const RECT& pr) {
    RECT t{pr.left, pr.top + p.px(30), pr.right, pr.top + p.px(76)};
    p.text(L"Exiting…", t, C_GOLD, p.f(26, FW_BOLD, F_SERIF), DT_CENTER | DT_VCENTER | DT_SINGLELINE);
    RECT s{pr.left, pr.top + p.px(76), pr.right, pr.top + p.px(104)};
    p.text(L"Settings saved. The game is closing.", s, C_SUB, p.f(15, FW_NORMAL), DT_CENTER | DT_VCENTER | DT_SINGLELINE);
}

static void paint_msg(const Painter& p, const RECT& pr, bool buttons) {
    const int pad = p.px(48);
    RECT t{pr.left + pad, pr.top + p.px(40), pr.right - pad, pr.bottom};
    HFONT tf = p.f(20, FW_NORMAL, F_UI);
    int th = p.wrapped_height(U.msg.text.empty() ? L" " : U.msg.text, tf, t.right - t.left);
    if (th > p.px(420)) th = p.px(420);
    t.bottom = t.top + th;
    p.text(U.msg.text, t, C_CREAM, tf, DT_LEFT | DT_WORDBREAK | DT_END_ELLIPSIS);
    int y = t.bottom + p.px(20);
    for (int b = 0; b < U.msg.bars; b++) {
        RECT m{pr.left + pad, y, pr.right - pad - p.px(70), y + p.px(24)};
        p.text(U.msg.bar_msg[b], m, C_SUB, p.f(15, FW_NORMAL), DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
        RECT pc{pr.right - pad - p.px(70), y, pr.right - pad, y + p.px(24)};
        p.text(std::to_wstring(U.msg.value[b]) + L"%", pc, C_CREAM, p.f(15, FW_SEMIBOLD), DT_RIGHT | DT_VCENTER | DT_SINGLELINE);
        RECT bar{pr.left + pad, y + p.px(30), pr.right - pad, y + p.px(40)};
        p.fill(bar, C_FIELD);
        p.frame(bar, C_INNER, 1);
        RECT fl = bar;
        fl.right = bar.left + (bar.right - bar.left) * (int)U.msg.value[b] / 100;
        p.fill(fl, C_GOLD);
        y += p.px(64);
    }
    if (!buttons) return;
    const bool yesno = (U.msg.type & 0x30) == 0x10;
    RECT b{pr.left, pr.bottom - p.px(68), pr.right, pr.bottom - p.px(26)};
    if (yesno) paint_buttons(p, b, {L"Yes", L"No"}, U.focus[S_MSG]);
    else paint_buttons(p, b, {L"OK"}, 0);
}

/* on-screen keyboard grid */
static const wchar_t* const OSK_ROWS[4][2] = {
    {L"1234567890", L"!@#$%^&*()"},
    {L"qwertyuiop", L"QWERTYUIOP"},
    {L"asdfghjkl'", L"ASDFGHJKL\""},
    {L"zxcvbnm,.-", L"ZXCVBNM;:_"},
};
enum { K_SHIFT = 0, K_SPACE, K_BACK, K_CANCEL, K_DONE };
static const double OSK_SPECIAL_W[5] = {2, 3, 2, 1.5, 1.5};
static const wchar_t* const OSK_SPECIAL[5] = {L"Shift", L"Space", L"⌫ Delete", L"Cancel", L"Done"};

static bool osk_key_enabled(int row, int col) {
    if (row < 4) {
        if (U.osk.edit.digits_only) return row == 0 && !U.osk_shift;
        return true;
    }
    if (col == K_SHIFT) return !U.osk.edit.digits_only;
    if (col == K_SPACE) return !U.osk.edit.digits_only && !U.osk.edit.no_space;
    return true;
}

static void paint_osk(const Painter& p, const RECT& pr) {
    const std::wstring title = U.osk.title.empty() ? L"Enter text" : U.osk.title;
    RECT t{pr.left + p.px(36), pr.top + p.px(24), pr.right - p.px(36), pr.top + p.px(58)};
    p.text(title, t, C_GOLD, p.f(22, FW_BOLD, F_SERIF), DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
    /* field */
    RECT fr{pr.left + p.px(36), pr.top + p.px(68), pr.right - p.px(36), pr.top + p.px(118)};
    p.fill(fr, C_FIELD);
    p.frame(fr, C_GOLD, 1);
    std::wstring shown;
    for (char16_t c : U.osk.edit.text) shown += U.osk.password ? L'●' : (wchar_t)c;
    HFONT ff = p.f(22, FW_NORMAL, F_UI);
    const int inner_l = fr.left + p.px(14), inner_r = fr.right - p.px(110);
    const size_t caret = std::min(U.osk.edit.caret, shown.size());
    const int cx_full = p.width_of(shown.substr(0, caret), ff);
    int offset = 0;
    if (cx_full > inner_r - inner_l - p.px(4)) offset = cx_full - (inner_r - inner_l - p.px(4));
    HRGN clip = CreateRectRgn(inner_l, fr.top, inner_r, fr.bottom);
    SelectClipRgn(p.dc, clip);
    RECT tr{inner_l - offset, fr.top, inner_r + 4000, fr.bottom};
    p.text(shown, tr, C_CREAM, ff, DT_LEFT | DT_VCENTER | DT_SINGLELINE);
    if (U.caret_on) {
        RECT cr{inner_l - offset + cx_full, fr.top + p.px(11), inner_l - offset + cx_full + std::max(1, p.px(2)), fr.bottom - p.px(11)};
        p.fill(cr, C_GOLD);
    }
    SelectClipRgn(p.dc, nullptr);
    DeleteObject(clip);
    RECT cnt{inner_r, fr.top, fr.right - p.px(14), fr.bottom};
    p.text(std::to_wstring(U.osk.edit.text.size()) + L" / " + std::to_wstring(U.osk.edit.limit), cnt, C_HINT, p.f(14, FW_NORMAL),
           DT_RIGHT | DT_VCENTER | DT_SINGLELINE);
    /* keys */
    const int gl = pr.left + p.px(36), gw = (pr.right - p.px(36)) - gl;
    const int kgap = p.px(6), kh = p.px(46);
    const int top = pr.top + p.px(136);
    const double unit = (gw - 9 * kgap) / 10.0;
    for (int r = 0; r < 4; r++) {
        const wchar_t* chars = OSK_ROWS[r][U.osk_shift ? 1 : 0];
        for (int c = 0; c < 10; c++) {
            const int x = gl + (int)(c * (unit + kgap));
            RECT k{x, top + r * (kh + kgap), x + (int)unit, top + r * (kh + kgap) + kh};
            const bool en = osk_key_enabled(r, c), f = U.osk_row == r && U.osk_col == c;
            p.fill(k, f && en ? C_FOCUS : C_KEY);
            p.frame(k, f && en ? C_GOLD : C_INNER, 1);
            p.text(std::wstring(1, chars[c]), k, en ? C_CREAM : C_GREY, p.f(20, FW_SEMIBOLD, F_UI), DT_CENTER | DT_VCENTER | DT_SINGLELINE);
            if (en) add_hit(k, H_KEY + r * 16 + c);
        }
    }
    double xu = 0;
    for (int c = 0; c < 5; c++) {
        const int x = gl + (int)(xu * (unit + kgap));
        const int w = (int)(OSK_SPECIAL_W[c] * unit + (OSK_SPECIAL_W[c] - 1) * kgap);
        xu += OSK_SPECIAL_W[c];
        RECT k{x, top + 4 * (kh + kgap), x + w, top + 4 * (kh + kgap) + kh};
        const bool en = osk_key_enabled(4, c), f = U.osk_row == 4 && U.osk_col == c;
        const bool lit = (c == K_SHIFT && U.osk_shift) || c == K_DONE;
        p.fill(k, f && en ? C_FOCUS : C_KEY);
        p.frame(k, f && en ? C_GOLD : (lit ? C_GOLD : C_INNER), 1);
        p.text(OSK_SPECIAL[c], k, en ? (lit ? C_GOLD : C_CREAM) : C_GREY, p.f(16, FW_SEMIBOLD, c == K_BACK ? F_SYMBOL : F_UI),
               DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        if (en) add_hit(k, H_KEY + 4 * 16 + c);
    }
    if (U.dev == DEV_KEYS) footer(p, pr, {{A_START, L"Done"}, {A_BACK, L"Cancel"}, {A_X, L"Delete"}});
    else footer(p, pr, {{A_OK, L"Type"}, {A_X, L"Delete"}, {A_Y, L"Space"}, {A_START, L"Done"}, {A_BACK, L"Cancel"}});
}

static void paint_panel(HDC dc, const RECT& cr) {
    const int w = cr.right - cr.left, h = cr.bottom - cr.top;
    if (w <= 0 || h <= 0) return;
    HDC m = CreateCompatibleDC(dc);
    BITMAPINFO bi{};
    bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth = w;
    bi.bmiHeader.biHeight = -h;
    bi.bmiHeader.biPlanes = 1;
    bi.bmiHeader.biBitCount = 32;
    void* bits = nullptr;
    HBITMAP bmp = CreateDIBSection(dc, &bi, DIB_RGB_COLORS, &bits, nullptr, 0);
    HGDIOBJ old = SelectObject(m, bmp);
    Painter p;
    p.dc = m;
    p.s = U.s;
    U.hits.clear();
    RECT pr{0, 0, w, h};
    p.panel(pr);
    switch (U.shown) {
    case S_MENU: paint_menu(p, pr); break;
    case S_SETTINGS: paint_settings(p, pr); break;
    case S_SAVES: paint_saves(p, pr); break;
    case S_EXIT: paint_exit(p, pr); break;
    case S_EXITING: paint_exiting(p, pr); break;
    case S_MSG: paint_msg(p, pr, true); break;
    case S_NOTICE: paint_msg(p, pr, false); break;
    case S_OSK: paint_osk(p, pr); break;
    default: break;
    }
    BitBlt(dc, 0, 0, w, h, m, 0, 0, SRCCOPY);
    SelectObject(m, old);
    DeleteObject(bmp);
    DeleteDC(m);
}

static void paint_toast(HDC dc, const RECT& cr) {
    const int w = cr.right - cr.left, h = cr.bottom - cr.top;
    HDC m = CreateCompatibleDC(dc);
    HBITMAP bmp = CreateCompatibleBitmap(dc, w, h);
    HGDIOBJ old = SelectObject(m, bmp);
    Painter p;
    p.dc = m;
    p.s = U.s;
    RECT r{0, 0, w, h};
    p.fill(r, C_BG);
    p.frame(r, C_GOLD, p.px(2));
    COLORREF dc_col = C_GOLD;
    switch (U.toast_cur.type) {
    case 'P': dc_col = RGB(196, 214, 232); break;
    case 'G': dc_col = RGB(222, 182, 72); break;
    case 'S': dc_col = RGB(176, 182, 190); break;
    case 'B': dc_col = RGB(176, 116, 70); break;
    default: break;
    }
    const int rad = p.px(20);
    p.disc(p.px(16) + rad, h / 2, rad, dc_col);
    p.disc(p.px(16) + rad, h / 2, rad - p.px(5), C_BG);
    p.disc(p.px(16) + rad, h / 2, rad - p.px(9), dc_col);
    const int tx = p.px(16) + 2 * rad + p.px(14);
    RECT a{tx, p.px(12), w - p.px(14), p.px(36)};
    p.text(U.toast_cur.title, a, C_HINT, p.f(14, FW_SEMIBOLD), DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
    RECT b{tx, p.px(36), w - p.px(14), h - p.px(10)};
    p.text(U.toast_cur.line, b, C_CREAM, p.f(18, FW_SEMIBOLD, F_UI), DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
    BitBlt(dc, 0, 0, w, h, m, 0, 0, SRCCOPY);
    SelectObject(m, old);
    DeleteObject(bmp);
    DeleteDC(m);
}

/* ---------------------------------------------------------------------------------- actions */
static void close_menu() {
    if (U.menu.empty()) return;
    save_settings_if_changed();
    U.menu.clear();
    U.menu_above = false;
    refresh();
}

static void open_menu() {
    U.menu.assign(1, S_MENU);
    U.focus[S_MENU] = 0;
    U.menu_above = U.osk.visible || U.msg.visible;
    refresh();
}

static void toggle_menu() {
    if (top_screen() == S_EXITING) return;
    if (!U.menu.empty() && (top_screen() == U.menu.back())) close_menu();
    else if (!U.menu.empty()) { U.menu_above = true; refresh(); }   // menu was under a dialog: bring it up
    else open_menu();
}

static void open_saves() {
    U.saves_dir = saves_root(&U.saves_note);
    U.saves = saves_scan(U.saves_dir);
    U.focus[S_SAVES] = 0;
    U.saves_first = 0;
    U.menu.push_back(S_SAVES);
    refresh();
}

static void start_exit() {
    U.menu.push_back(S_EXITING);
    if (g_settings != g_settings_saved && g_cfg.settings_on) settings_save(nullptr);
    log("Exit Game chosen: asking the game to quit (REQUEST_EXITGAME)");
    refresh();
    UpdateWindow(U.panel);
    SetTimer(U.panel, T_EXIT, 60, nullptr);   // after "Exiting..." is on screen
}

static void osk_press(int row, int col);

static void on_action(Act a) {
    const Screen top = top_screen();
    switch (top) {
    case S_MENU: {
        int& f = U.focus[S_MENU];
        if (a == A_UP) f = (f + 3) % 4;
        else if (a == A_DOWN) f = (f + 1) % 4;
        else if (a == A_BACK) { close_menu(); return; }
        else if (a == A_OK) {
            if (f == 0) { close_menu(); return; }
            if (f == 1) { U.focus[S_SETTINGS] = 0; U.menu.push_back(S_SETTINGS); build_sizes(); refresh(); return; }
            if (f == 2) { open_saves(); return; }
            if (f == 3) { U.focus[S_EXIT] = 0; U.menu.push_back(S_EXIT); refresh(); return; }
        }
        break;
    }
    case S_SETTINGS: {
        int& f = U.focus[S_SETTINGS];
        const int n = (int)settings_rows().size();
        if (a == A_UP) f = (f + n - 1) % n;
        else if (a == A_DOWN) f = (f + 1) % n;
        else if (a == A_LEFT) change_setting(f, -1);
        else if (a == A_RIGHT || a == A_OK) change_setting(f, +1);
        else if (a == A_BACK) { save_settings_if_changed(); U.menu.pop_back(); refresh(); return; }
        break;
    }
    case S_SAVES: {
        int& f = U.focus[S_SAVES];
        const int n = (int)U.saves.size();
        if (a == A_UP && n) f = (f + n - 1) % n;
        else if (a == A_DOWN && n) f = (f + 1) % n;
        else if (a == A_BACK) { U.menu.pop_back(); refresh(); return; }
        else if (a == A_OK && n) {
            std::wstring dest, err;
            if (saves_backup(U.saves[f], &dest, &err)) set_status(L"Backed up to " + dest);
            else set_status(err);
        } else if (a == A_X) {
            const std::wstring target = n ? U.saves[f].path : U.saves_dir;
            if (GetFileAttributesW(target.c_str()) == INVALID_FILE_ATTRIBUTES) set_status(L"The folder does not exist yet.");
            else ShellExecuteW(nullptr, L"open", target.c_str(), nullptr, nullptr, SW_SHOWNORMAL);
        }
        break;
    }
    case S_EXIT: {
        int& f = U.focus[S_EXIT];
        if (a == A_LEFT || a == A_RIGHT || a == A_UP || a == A_DOWN) f = 1 - f;
        else if (a == A_BACK) { U.menu.pop_back(); refresh(); return; }
        else if (a == A_OK) {
            if (f == 1) { start_exit(); return; }
            U.menu.pop_back();
            refresh();
            return;
        }
        break;
    }
    case S_MSG: {
        const bool yesno = (U.msg.type & 0x30) == 0x10;
        const bool can_cancel = !(U.msg.type & 0x80);
        int& f = U.focus[S_MSG];
        if (yesno && (a == A_LEFT || a == A_RIGHT || a == A_UP || a == A_DOWN)) f = 1 - f;
        else if (a == A_OK) { msg_answer(yesno ? (f == 0 ? BTN_YES : BTN_NO) : 1); pull_dialogs(); refresh(); return; }
        else if (a == A_BACK && can_cancel) { msg_answer(BTN_ESCAPE); pull_dialogs(); refresh(); return; }
        break;
    }
    case S_OSK: {
        if (a == A_BACK) { osk_finish(false); pull_dialogs(); refresh(); return; }
        if (a == A_START) { osk_finish(true); pull_dialogs(); refresh(); return; }
        if (a == A_X) { osk_press(4, K_BACK); return; }
        if (a == A_Y) { osk_press(4, K_SPACE); return; }
        if (a == A_LB || a == A_RB) {
            std::lock_guard<std::mutex> lk(g_dlg_mu);
            if (a == A_LB) g_osk.edit.left(); else g_osk.edit.right();
            U.osk.edit = g_osk.edit;
            break;
        }
        if (a == A_OK) { osk_press(U.osk_row, U.osk_col); return; }
        int r = U.osk_row, c = U.osk_col;
        auto special_center = [](int col) { double x = 0; for (int k = 0; k < col; k++) x += OSK_SPECIAL_W[k]; return x + OSK_SPECIAL_W[col] / 2; };
        auto special_at = [](double x) { double acc = 0; for (int k = 0; k < 5; k++) { acc += OSK_SPECIAL_W[k]; if (x < acc) return k; } return 4; };
        for (int tries = 0; tries < 12; tries++) {   // skip disabled keys
            if (a == A_LEFT) c = r == 4 ? (c + 4) % 5 : (c + 9) % 10;
            else if (a == A_RIGHT) c = r == 4 ? (c + 1) % 5 : (c + 1) % 10;
            else if (a == A_UP) { if (r == 4) { c = std::min(9, (int)special_center(c)); r = 3; } else if (r == 0) { c = special_at(c + 0.5); r = 4; } else r--; }
            else if (a == A_DOWN) { if (r == 3) { c = special_at(c + 0.5); r = 4; } else if (r == 4) { c = std::min(9, (int)special_center(c)); r = 0; } else r++; }
            else break;
            if (osk_key_enabled(r, c)) break;
        }
        U.osk_row = r;
        U.osk_col = c;
        break;
    }
    default:
        break;
    }
    InvalidateRect(U.panel, nullptr, FALSE);
}

static void osk_type(const std::u16string& s) {
    std::lock_guard<std::mutex> lk(g_dlg_mu);
    if (!g_osk.visible) return;
    g_osk.edit.insert_text(s);
    U.osk.edit = g_osk.edit;
}

static void osk_press(int row, int col) {
    if (!osk_key_enabled(row, col)) return;
    U.osk_row = row;
    U.osk_col = col;
    U.caret_on = true;
    if (row < 4) {
        osk_type(std::u16string(1, (char16_t)OSK_ROWS[row][U.osk_shift ? 1 : 0][col]));
    } else if (col == K_SHIFT) {
        U.osk_shift = !U.osk_shift;
    } else if (col == K_SPACE) {
        osk_type(u" ");
    } else if (col == K_BACK) {
        std::lock_guard<std::mutex> lk(g_dlg_mu);
        g_osk.edit.backspace();
        U.osk.edit = g_osk.edit;
    } else if (col == K_CANCEL) {
        osk_finish(false); pull_dialogs(); refresh(); return;
    } else if (col == K_DONE) {
        osk_finish(true); pull_dialogs(); refresh(); return;
    }
    InvalidateRect(U.panel, nullptr, FALSE);
}

/* Which device drives the overlay: picks the button glyphs, and logs each change of source, so a run's
 * log shows whether the keyboard, the mouse or a controller made the choices. */
/* The prompt style follows Settings > Button prompts: forced, or (Automatic) the device used last; before
 * anything was used, the controller that is connected (prompt_family in sysui_logic.cpp). */
static void update_dev() {
    const int fam = prompt_family(g_settings.prompts, U.last_family, U.any_input, U.connected);
    const Dev d = fam == PAD_PLAYSTATION ? DEV_PS : (fam == PAD_XBOX ? DEV_XBOX : DEV_KEYS);
    if (d != U.dev) {
        U.dev = d;
        log("prompts: %s (%s)", d == DEV_PS ? "PlayStation" : (d == DEV_XBOX ? "Xbox" : "keyboard & mouse"),
            g_settings.prompts == PROMPTS_AUTO ? "automatic" : "set in Settings");
        if (U.panel) InvalidateRect(U.panel, nullptr, FALSE);
    }
}

static void use_input(int family, const char* source) {
    static const char* last = nullptr;
    U.last_family = family;
    U.any_input = true;
    if (last != source) {
        last = source;
        log("input: %s", source);
    }
    update_dev();
}

static void on_key(WPARAM vk, unsigned mods) {
    use_input(PAD_NONE, "keyboard");
    const Screen top = top_screen();
    if (top == S_OSK) {
        U.caret_on = true;
        std::lock_guard<std::mutex> lk(g_dlg_mu);
        OskText& e = g_osk.edit;
        bool handled = true;
        switch (vk) {
        case VK_LEFT: e.left(); break;
        case VK_RIGHT: e.right(); break;
        case VK_HOME: e.home(); break;
        case VK_END: e.end(); break;
        case VK_BACK: e.backspace(); break;
        case VK_DELETE: e.del(); break;
        case 'V':
            if (mods & MOD_CTRL_BIT) {
                if (OpenClipboard(U.panel)) {
                    HANDLE h = GetClipboardData(CF_UNICODETEXT);
                    const wchar_t* t = h ? (const wchar_t*)GlobalLock(h) : nullptr;
                    if (t) { e.insert_text(std::u16string((const char16_t*)t)); GlobalUnlock(h); }
                    CloseClipboard();
                }
            } else handled = false;
            break;
        default: handled = false; break;
        }
        U.osk.edit = e;
        if (handled) { InvalidateRect(U.panel, nullptr, FALSE); return; }
        if (vk == VK_RETURN) { PostMessageW(U.panel, WM_SYSUI_KEY + 100, 1, 0); return; }    // done (outside the lock)
        if (vk == VK_ESCAPE) { PostMessageW(U.panel, WM_SYSUI_KEY + 100, 0, 0); return; }    // cancel
        if (vk == VK_UP) { PostMessageW(U.panel, WM_SYSUI_KEY + 101, A_UP, 0); return; }
        if (vk == VK_DOWN) { PostMessageW(U.panel, WM_SYSUI_KEY + 101, A_DOWN, 0); return; }
        return;
    }
    switch (vk) {
    case VK_UP: on_action(A_UP); break;
    case VK_DOWN: on_action(A_DOWN); break;
    case VK_LEFT: on_action(A_LEFT); break;
    case VK_RIGHT: on_action(A_RIGHT); break;
    case VK_RETURN: case VK_SPACE: on_action(A_OK); break;
    case VK_ESCAPE: case VK_BACK: on_action(A_BACK); break;
    case 'O': if (top == S_SAVES) on_action(A_X); break;
    case 'Y': if (top == S_MSG && (U.msg.type & 0x30) == 0x10) { U.focus[S_MSG] = 0; on_action(A_OK); } break;
    case 'N': if (top == S_MSG && (U.msg.type & 0x30) == 0x10) { U.focus[S_MSG] = 1; on_action(A_OK); } break;
    default: break;
    }
}

static void on_char(wchar_t c) {
    if (top_screen() != S_OSK || c < 0x20 || c == 0x7F) return;
    U.caret_on = true;
    osk_type(std::u16string(1, (char16_t)c));
    InvalidateRect(U.panel, nullptr, FALSE);
}

static void on_click(int id) {
    const Screen top = top_screen();
    use_input(PAD_NONE, "mouse");
    if (id >= H_KEY) { osk_press((id - H_KEY) / 16, (id - H_KEY) % 16); return; }
    if (id >= H_INC) { U.focus[S_SETTINGS] = id - H_INC; change_setting(id - H_INC, +1); InvalidateRect(U.panel, nullptr, FALSE); return; }
    if (id >= H_DEC) { U.focus[S_SETTINGS] = id - H_DEC; change_setting(id - H_DEC, -1); InvalidateRect(U.panel, nullptr, FALSE); return; }
    if (id >= H_FOOT) { on_action((Act)(id - H_FOOT)); return; }
    if (id >= H_BUTTON) {
        if (top == S_EXIT) U.focus[S_EXIT] = id - H_BUTTON;
        if (top == S_MSG) U.focus[S_MSG] = id - H_BUTTON;
        on_action(A_OK);
        return;
    }
    if (top == S_MENU) { U.focus[top] = id - H_ROW; on_action(A_OK); return; }
    if (top == S_SAVES) { U.focus[top] = id - H_ROW; InvalidateRect(U.panel, nullptr, FALSE); return; }   // select; Back up is a button
    if (top == S_SETTINGS) { U.focus[S_SETTINGS] = id - H_ROW; change_setting(id - H_ROW, +1); InvalidateRect(U.panel, nullptr, FALSE); }
}

static void on_hover(int id) {
    const Screen top = top_screen();
    int* f = nullptr;
    int v = -1;
    if (id >= H_FOOT && id < H_DEC) return;
    if (id >= H_KEY && top == S_OSK) { U.osk_row = (id - H_KEY) / 16; U.osk_col = (id - H_KEY) % 16; InvalidateRect(U.panel, nullptr, FALSE); return; }
    if (id >= H_INC) v = id - H_INC;
    else if (id >= H_DEC) v = id - H_DEC;
    else if (id >= H_BUTTON) v = id - H_BUTTON;
    else v = id - H_ROW;
    if (top == S_MENU || top == S_SETTINGS || top == S_SAVES || ((top == S_EXIT || top == S_MSG) && id >= H_BUTTON && id < H_DEC)) f = &U.focus[top];
    if (f && *f != v) { *f = v; InvalidateRect(U.panel, nullptr, FALSE); }
}

static int hit_at(int x, int y) {
    for (auto it = U.hits.rbegin(); it != U.hits.rend(); ++it) {
        POINT pt{x, y};
        if (PtInRect(&it->r, pt)) return it->id;
    }
    return -1;
}

/* ------------------------------------------------------------------------------------- pad */
static void poll_pad() {
    const PadRead pr = pads_read();
    const uint32_t cur = pr.buttons, pressed = cur & ~U.pad_prev;
    U.pad_prev = cur;
    if (!U.connected_seen || pr.connected != U.connected) {   // plugged in / switched / unplugged
        static const char* const names[] = {"none", "Xbox", "PlayStation", "other (A/B/X/Y positions)"};
        log("controllers: connected = %s (%d pad%s)", names[pr.connected & 3], pr.pads, pr.pads == 1 ? "" : "s");
        const bool first = !U.connected_seen;
        U.connected_seen = true;
        U.connected = pr.connected;
        if (!first && pr.connected != PAD_NONE) { U.last_family = pr.connected; U.any_input = true; }   // a new pad
        else if (!first && U.last_family != PAD_NONE) U.last_family = PAD_NONE;    // the pad in use is gone
        update_dev();
    }
    if (pressed && pr.active != PAD_NONE && pr.kind[0]) use_input(pr.active, pr.kind);
    if ((pressed & NAV_GUIDE) && (U.capture || process_in_front())) { toggle_menu(); return; }
    if (!U.capture || U.suspended) return;
    static const struct { uint32_t b; Act a; } map[] = {
        {NAV_A, A_OK}, {NAV_B, A_BACK}, {NAV_X, A_X}, {NAV_Y, A_Y}, {NAV_START, A_START}, {NAV_LB, A_LB}, {NAV_RB, A_RB}};
    for (auto& m : map)
        if (pressed & m.b) { on_action(m.a); return; }
    static const struct { uint32_t b; Act a; } dirs[] = {{NAV_UP, A_UP}, {NAV_DOWN, A_DOWN}, {NAV_LEFT, A_LEFT}, {NAV_RIGHT, A_RIGHT}};
    const ULONGLONG now = GetTickCount64();
    for (auto& d : dirs) {
        if (pressed & d.b) { U.rep_btn = d.b; U.rep_next = now + 300; on_action(d.a); return; }
    }
    if (U.rep_btn && (cur & U.rep_btn) && now >= U.rep_next) {
        U.rep_next = now + 80;
        for (auto& d : dirs) if (d.b == U.rep_btn) on_action(d.a);
    } else if (U.rep_btn && !(cur & U.rep_btn)) {
        U.rep_btn = 0;
    }
}

/* ----------------------------------------------------------------------------------- toasts */
static void toast_tick() {
    const ULONGLONG now = GetTickCount64();
    const bool front = process_in_front();
    if (U.toast_on && now >= U.toast_until) {
        U.toast_on = false;
        ShowWindow(U.toast, SW_HIDE);
    }
    if (U.toast_on && !front) ShowWindow(U.toast, SW_HIDE);
    if (!U.toast_on && !U.toasts.empty() && front) {
        U.toast_cur = U.toasts.front();
        U.toasts.pop_front();
        U.toast_on = true;
        U.toast_until = now + 4500;
        const GameRect a = area();
        const double s = std::max(0.5, std::min(a.h / 720.0, a.w / 1280.0));
        U.s = s;
        const int w = (int)(420 * s), h = (int)(84 * s), m = (int)(24 * s);
        SetWindowPos(U.toast, HWND_TOPMOST, a.x + a.w - w - m, a.y + m, w, h, SWP_NOACTIVATE | SWP_SHOWWINDOW);
        InvalidateRect(U.toast, nullptr, FALSE);
    }
}

/* ------------------------------------------------------------------------------- window procs */
static void game_rect_changed() {
    const GameRect r = game_rect();
    if (!U.rect_seen && r.w > 0 && r.h > 0) {
        U.rect_seen = true;
        if (!g_settings_file_found) {   // nothing saved: the current window is the baseline
            g_settings.window_w = g_settings_saved.window_w = r.w;
            g_settings.window_h = g_settings_saved.window_h = r.h;
        } else if (!g_env_hidpi) {
            if (g_settings.display_mode == 1) request_window_mode({1, g_settings.window_w, g_settings.window_h});
            else if (std::abs(r.w - g_settings.window_w) > 8 || std::abs(r.h - g_settings.window_h) > 8)
                request_window_mode({0, g_settings.window_w, g_settings.window_h});
        }
    }
    refresh();
}

static LRESULT CALLBACK panel_proc(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    switch (m) {
    case WM_MOUSEACTIVATE: return MA_NOACTIVATE;
    case WM_ERASEBKGND: return 1;
    case WM_PAINT: {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT cr;
        GetClientRect(h, &cr);
        paint_panel(dc, cr);
        EndPaint(h, &ps);
        return 0;
    }
    case WM_MOUSEMOVE: {
        const int id = hit_at((short)LOWORD(lp), (short)HIWORD(lp));
        if (id >= 0) on_hover(id);
        return 0;
    }
    case WM_LBUTTONDOWN: {
        const int id = hit_at((short)LOWORD(lp), (short)HIWORD(lp));
        if (id >= 0) on_click(id);
        return 0;
    }
    case WM_RBUTTONDOWN: on_action(A_BACK); return 0;
    case WM_MOUSEWHEEL: on_action(GET_WHEEL_DELTA_WPARAM(wp) > 0 ? A_UP : A_DOWN); return 0;
    case WM_TIMER:
        if (wp == T_PAD) poll_pad();
        else if (wp == T_EXIT) { KillTimer(h, T_EXIT); ps3_host_quit("SAUD System UI: Exit Game"); }
        else if (wp == T_SLOW) {
            U.slow_ticks++;
            const ULONGLONG now = GetTickCount64();
            /* a notice, or a dialog the title closed with a delay, leaves on time */
            bool changed = false;
            {
                std::lock_guard<std::mutex> lk(g_dlg_mu);
                if (g_msg.visible && !g_msg.open && g_msg.hide_at_ms && now >= g_msg.hide_at_ms) {
                    g_msg.visible = false;
                    g_msg.serial++;
                    changed = true;
                }
            }
            if (changed) pull_dialogs();
            const bool front = process_in_front();
            if (changed || (U.suspended && front) || (!U.suspended && top_screen() != S_NONE && !front)) refresh();
            if (U.shown == S_OSK && (U.slow_ticks % 2) == 0) { U.caret_on = !U.caret_on; InvalidateRect(U.panel, nullptr, FALSE); }
            if (!U.status.empty() && now >= U.status_until) { U.status.clear(); InvalidateRect(U.panel, nullptr, FALSE); }
            if (U.audio_pending && (U.slow_ticks % 8) == 0) apply_volume();
            if ((U.slow_ticks % 4) == 0) {
                std::vector<Toast> t;
                trophy_poll(&t);
                if (g_settings.trophy_toasts) for (auto& x : t) U.toasts.push_back(x);
            }
            toast_tick();
        }
        return 0;
    case WM_SYSUI_TOGGLE: toggle_menu(); return 0;
    case WM_SYSUI_KEY: if (U.capture) on_key(wp, (unsigned)lp); return 0;
    case WM_SYSUI_KEY + 100: osk_finish(wp != 0); pull_dialogs(); refresh(); return 0;
    case WM_SYSUI_KEY + 101: on_action((Act)wp); return 0;
    case WM_SYSUI_CHAR: if (U.capture) on_char((wchar_t)wp); return 0;
    case WM_SYSUI_REFRESH: pull_dialogs(); refresh(); return 0;
    case WM_SYSUI_GAMEWND: game_rect_changed(); return 0;
    default: break;
    }
    return DefWindowProcW(h, m, wp, lp);
}

static LRESULT CALLBACK dim_proc(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    switch (m) {
    case WM_MOUSEACTIVATE: return MA_NOACTIVATEANDEAT;
    case WM_ERASEBKGND: {
        RECT r;
        GetClientRect(h, &r);
        FillRect((HDC)wp, &r, (HBRUSH)GetStockObject(BLACK_BRUSH));
        return 1;
    }
    default: break;
    }
    return DefWindowProcW(h, m, wp, lp);
}

static LRESULT CALLBACK toast_proc(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    switch (m) {
    case WM_NCHITTEST: return HTTRANSPARENT;
    case WM_MOUSEACTIVATE: return MA_NOACTIVATE;
    case WM_ERASEBKGND: return 1;
    case WM_PAINT: {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT cr;
        GetClientRect(h, &cr);
        paint_toast(dc, cr);
        EndPaint(h, &ps);
        return 0;
    }
    default: break;
    }
    return DefWindowProcW(h, m, wp, lp);
}

static void read_game_title() {
    wchar_t buf[1024];
    DWORD n = GetEnvironmentVariableW(L"PS3_VFS_ROOT", buf, 1024);
    if (n && n < 1024) {
        const std::wstring p = std::wstring(buf, n) + L"\\PS3_GAME\\PARAM.SFO";
        HANDLE h = CreateFileW(p.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, 0, nullptr);
        if (h != INVALID_HANDLE_VALUE) {
            std::string d(64 * 1024, '\0');
            DWORD got = 0;
            ReadFile(h, &d[0], (DWORD)d.size(), &got, nullptr);
            CloseHandle(h);
            d.resize(got);
            std::map<std::string, std::string> s;
            psf_parse((const uint8_t*)d.data(), d.size(), &s, nullptr);
            U.title = utf8_to_wide(s["TITLE"]);
            U.title_id = utf8_to_wide(s["TITLE_ID"]);
        }
    }
    if (U.title.empty()) {
        n = GetEnvironmentVariableW(L"PS3_TITLE", buf, 1024);
        U.title = (n && n < 1024) ? std::wstring(buf, n) : L"PS3 Game";
    }
}

static void ui_thread() {
    dpi_make_thread_aware();
    CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);
    HINSTANCE inst = GetModuleHandleW(nullptr);
    WNDCLASSEXW wc{};
    wc.cbSize = sizeof wc;
    wc.hInstance = inst;
    wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
    wc.lpfnWndProc = panel_proc;
    wc.lpszClassName = L"SaudSystemUiPanel";
    RegisterClassExW(&wc);
    wc.lpfnWndProc = dim_proc;
    wc.lpszClassName = L"SaudSystemUiDim";
    RegisterClassExW(&wc);
    wc.lpfnWndProc = toast_proc;
    wc.lpszClassName = L"SaudSystemUiToast";
    RegisterClassExW(&wc);
    const DWORD ex = WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE;
    U.dim = CreateWindowExW(ex | WS_EX_LAYERED, L"SaudSystemUiDim", L"", WS_POPUP, 0, 0, 1, 1, nullptr, nullptr, inst, nullptr);
    SetLayeredWindowAttributes(U.dim, 0, 140, LWA_ALPHA);
    U.panel = CreateWindowExW(ex, L"SaudSystemUiPanel", L"SAUD System UI", WS_POPUP, 0, 0, 1, 1, nullptr, nullptr, inst, nullptr);
    U.toast = CreateWindowExW(ex | WS_EX_LAYERED | WS_EX_TRANSPARENT, L"SaudSystemUiToast", L"", WS_POPUP, 0, 0, 1, 1, nullptr, nullptr, inst, nullptr);
    SetLayeredWindowAttributes(U.toast, 0, 240, LWA_ALPHA);
    if (!U.panel || !U.dim || !U.toast) {
        log("could not create the overlay windows (error %lu): overlay off", GetLastError());
        return;
    }
    read_game_title();
    trophy_init();
    if (g_settings.volume != 100) apply_volume();
    g_ui_hwnd.store(U.panel);
    SetTimer(U.panel, T_SLOW, 250, nullptr);
    update_pad_timer();
    pull_dialogs();         // a dialog may have opened before this thread was up
    game_rect_changed();    // and the game window may already be hooked (its first notice went nowhere)
    log("ready: F10 or the Guide/PS button opens the Quick Menu");
    MSG msg;
    while (GetMessageW(&msg, nullptr, 0, 0) > 0) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
}

void ui_start() {
    std::thread(ui_thread).detach();
}

}  // namespace sysui
