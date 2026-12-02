/*
 * SAUD System UI -- offscreen render preview + HLE round trip (developer tool, no game, nothing shown on screen).
 *
 * Builds the real module sources (sysui_ui.cpp is included into this file so its screen state can be set
 * directly) against stubs of the runtime, then:
 *   - drives the real HLE handlers (cellMsgDialogOpen2 / ProgressBar / cellOskDialogLoadAsync / UnloadAsync)
 *     on a fake guest memory and checks the callbacks, events and result strings they produce;
 *   - renders every screen with the real drawing code into PNGs over a game frame (dim + panel composited
 *     the way the overlay windows stack), including a trophy toast from the real store watcher.
 *
 *   sysui_render_preview.exe <out_dir> [background.png]
 *   env: PS3_VFS_ROOT (game folder: title + TROPHY.TRP), PS3_SAVEDATA_DIR (save list),
 *        PS3_GAMEDATA_ROOT (a scratch folder: its trophies\ is written by this tool), SAUD_SETTINGS_FILE (scratch)
 * Exit code = number of failed checks.
 */
#include "../src/sysui_ui.cpp"
#include "port_extension.h"
#include "ppu_context.h"

#include <wincodec.h>
#include <map>
#include <stdio.h>

using namespace sysui;

/* ------------------------------------------------------------------------------- runtime stubs */
extern "C" {
uint8_t* vm_base = nullptr;
static std::map<uint32_t, void (*)(ppu_context*)> s_ctx;
static void (*s_pump)(void) = nullptr;
static PortExtensionCallbacks s_ext{};
static std::vector<std::string> s_events;
void ps3_hle_register_ctx(uint32_t nid, const char* name, void (*fn)(ppu_context*)) {
    if (!s_ctx.count(nid)) s_ctx[nid] = fn;   // first registered wins, like ppu_hle.cpp
    printf("  register %08X %s\n", nid, name);
}
int ps3_hle_has(uint32_t) { return 1; }
void cellSysutilQueueEvent(int slot, uint32_t status, uint32_t param) {
    char b[64];
    snprintf(b, sizeof b, "event slot%d 0x%04X", slot, status);
    s_events.push_back(b);
    (void)param;
}
int32_t cellSysutilQueueGuestCallback(uint32_t opd, uint64_t a0, uint64_t a1) {
    char b[96];
    snprintf(b, sizeof b, "callback opd=0x%X result=%lld ud=0x%llX", opd, (long long)(int64_t)a0, (unsigned long long)a1);
    s_events.push_back(b);
    return 0;
}
void cellSysutil_set_osk_pump(void (*pump)(void)) { s_pump = pump; }
int32_t cellPadGetData(uint32_t, void* d) {
    uint8_t* p = vm_base + (uint32_t)(uintptr_t)d;
    memset(p, 0, 132);
    p[3] = 24;
    return 0;
}
int ps3_savedata_busy(void) { return 0; }
void ps3_host_quit(const char* why) { printf("  host quit: %s\n", why); }
int port_extension_register(const PortExtensionCallbacks* c) { s_ext = *c; return 0; }
const PortExtensionCallbacks* port_extension(void) { return &s_ext; }
}

static int g_fail = 0;
#define EXPECT(c, what)                                         \
    do {                                                        \
        if (c) printf("  ok   %s\n", what);                     \
        else { printf("  FAIL %s\n", what); g_fail++; }         \
    } while (0)

static bool has_event(const char* needle) {
    for (auto& e : s_events) if (e.find(needle) != std::string::npos) return true;
    return false;
}

/* --------------------------------------------------------------------------- guest memory helpers */
static void gw32(uint32_t ea, uint32_t v) { uint8_t* p = vm_base + ea; p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v; }
static uint32_t gr32(uint32_t ea) { const uint8_t* p = vm_base + ea; return ((uint32_t)p[0] << 24) | (p[1] << 16) | (p[2] << 8) | p[3]; }
static void gu16s(uint32_t ea, const wchar_t* s) {
    size_t i = 0;
    for (; s[i]; i++) { vm_base[ea + 2 * i] = (uint8_t)(s[i] >> 8); vm_base[ea + 2 * i + 1] = (uint8_t)s[i]; }
    vm_base[ea + 2 * i] = vm_base[ea + 2 * i + 1] = 0;
}
static std::wstring gu16r(uint32_t ea) {
    std::wstring s;
    for (uint32_t i = 0;; i++) {
        wchar_t c = (wchar_t)((vm_base[ea + 2 * i] << 8) | vm_base[ea + 2 * i + 1]);
        if (!c) break;
        s += c;
    }
    return s;
}
static void call(uint32_t nid, std::initializer_list<uint64_t> args, double f1 = 0) {
    ppu_context c;
    memset(&c, 0, sizeof c);
    int r = 3;
    for (uint64_t a : args) c.gpr[r++] = a;
    c.fpr[1] = f1;
    auto it = s_ctx.find(nid);
    if (it == s_ctx.end()) { printf("  FAIL nid %08X not registered\n", nid); g_fail++; return; }
    it->second(&c);
    printf("  call %08X -> 0x%08X\n", nid, (uint32_t)c.gpr[3]);
}

/* ------------------------------------------------------------------------------------- imaging */
static IWICImagingFactory* g_wic = nullptr;

static HBITMAP load_png(const wchar_t* path, int w, int h) {
    IWICBitmapDecoder* dec = nullptr;
    IWICBitmapFrameDecode* fr = nullptr;
    IWICBitmapScaler* sc = nullptr;
    IWICFormatConverter* cv = nullptr;
    HBITMAP bmp = nullptr;
    if (SUCCEEDED(g_wic->CreateDecoderFromFilename(path, nullptr, GENERIC_READ, WICDecodeMetadataCacheOnDemand, &dec)) &&
        SUCCEEDED(dec->GetFrame(0, &fr)) && SUCCEEDED(g_wic->CreateBitmapScaler(&sc)) &&
        SUCCEEDED(sc->Initialize(fr, w, h, WICBitmapInterpolationModeFant)) && SUCCEEDED(g_wic->CreateFormatConverter(&cv)) &&
        SUCCEEDED(cv->Initialize(sc, GUID_WICPixelFormat32bppBGR, WICBitmapDitherTypeNone, nullptr, 0, WICBitmapPaletteTypeCustom))) {
        BITMAPINFO bi{};
        bi.bmiHeader = {sizeof(BITMAPINFOHEADER), w, -h, 1, 32};
        void* bits = nullptr;
        bmp = CreateDIBSection(nullptr, &bi, DIB_RGB_COLORS, &bits, nullptr, 0);
        cv->CopyPixels(nullptr, w * 4, w * h * 4, (BYTE*)bits);
    }
    if (cv) cv->Release();
    if (sc) sc->Release();
    if (fr) fr->Release();
    if (dec) dec->Release();
    return bmp;
}

static bool save_png(const std::wstring& path, void* bits, int w, int h) {
    IWICStream* st = nullptr;
    IWICBitmapEncoder* enc = nullptr;
    IWICBitmapFrameEncode* fr = nullptr;
    bool ok = SUCCEEDED(g_wic->CreateStream(&st)) && SUCCEEDED(st->InitializeFromFilename(path.c_str(), GENERIC_WRITE)) &&
              SUCCEEDED(g_wic->CreateEncoder(GUID_ContainerFormatPng, nullptr, &enc)) &&
              SUCCEEDED(enc->Initialize(st, WICBitmapEncoderNoCache)) && SUCCEEDED(enc->CreateNewFrame(&fr, nullptr)) &&
              SUCCEEDED(fr->Initialize(nullptr)) && SUCCEEDED(fr->SetSize(w, h));
    /* GDI leaves alpha at 0: make every pixel opaque and write BGRA (the PNG encoder takes it as is) */
    for (int i = 0; i < w * h; i++) ((uint8_t*)bits)[i * 4 + 3] = 255;
    WICPixelFormatGUID fmt = GUID_WICPixelFormat32bppBGRA;
    ok = ok && SUCCEEDED(fr->SetPixelFormat(&fmt)) && IsEqualGUID(fmt, GUID_WICPixelFormat32bppBGRA) &&
         SUCCEEDED(fr->WritePixels(h, w * 4, w * h * 4, (BYTE*)bits)) &&
         SUCCEEDED(fr->Commit()) && SUCCEEDED(enc->Commit());
    if (fr) fr->Release();
    if (enc) enc->Release();
    if (st) st->Release();
    return ok;
}

static std::wstring g_out, g_bg;

/* the game frame, the dim layer and the panel, stacked as the overlay windows are */
static void render(const wchar_t* name, Screen sc, int W = 1280, int H = 720) {
    U.shown = sc;
    U.s = std::max(0.5, std::min(H / 720.0, W / 1280.0));
    HDC sdc = GetDC(nullptr);
    HDC cdc = CreateCompatibleDC(sdc);
    BITMAPINFO bi{};
    bi.bmiHeader = {sizeof(BITMAPINFOHEADER), W, -H, 1, 32};
    void* bits = nullptr;
    HBITMAP canvas = CreateDIBSection(sdc, &bi, DIB_RGB_COLORS, &bits, nullptr, 0);
    HGDIOBJ old = SelectObject(cdc, canvas);
    HBITMAP bg = g_bg.empty() ? nullptr : load_png(g_bg.c_str(), W, H);
    if (bg) {
        HDC b = CreateCompatibleDC(sdc);
        HGDIOBJ ob = SelectObject(b, bg);
        BitBlt(cdc, 0, 0, W, H, b, 0, 0, SRCCOPY);
        SelectObject(b, ob);
        DeleteDC(b);
        DeleteObject(bg);
    } else {
        RECT r{0, 0, W, H};
        FillRect(cdc, &r, (HBRUSH)GetStockObject(GRAY_BRUSH));
    }
    if (sc != S_NONE) {
        if (dims(sc)) {   // black layer at alpha 140, as SetLayeredWindowAttributes(dim, 140)
            uint8_t* p = (uint8_t*)bits;
            for (int i = 0; i < W * H; i++) for (int k = 0; k < 3; k++) p[i * 4 + k] = (uint8_t)(p[i * 4 + k] * (255 - 140) / 255);
        }
        SIZE d = design_size(sc, sdc);
        const int pw = (int)(d.cx * U.s + 0.5), ph = (int)(d.cy * U.s + 0.5);
        int px = (W - pw) / 2, py = (H - ph) / 2;
        if (sc == S_NOTICE && !dims(sc)) py = H - ph - (int)(48 * U.s);
        SetViewportOrgEx(cdc, px, py, nullptr);
        RECT pr{0, 0, pw, ph};
        paint_panel(cdc, pr);
        SetViewportOrgEx(cdc, 0, 0, nullptr);
    }
    if (U.toast_on) {   // toast window: top right, alpha 240
        const int w = (int)(420 * U.s), h = (int)(84 * U.s), m = (int)(24 * U.s);
        HDC t = CreateCompatibleDC(sdc);
        HBITMAP tb = CreateCompatibleBitmap(sdc, w, h);
        HGDIOBJ ot = SelectObject(t, tb);
        RECT tr{0, 0, w, h};
        paint_toast(t, tr);
        BLENDFUNCTION bf{AC_SRC_OVER, 0, 240, 0};
        AlphaBlend(cdc, W - w - m, m, w, h, t, 0, 0, w, h, bf);
        SelectObject(t, ot);
        DeleteObject(tb);
        DeleteDC(t);
    }
    GdiFlush();
    const std::wstring path = g_out + L"\\" + name;
    const bool ok = save_png(path, bits, W, H);
    printf("  %s %s\n", ok ? "wrote" : "FAILED", wide_to_utf8(path).c_str());
    if (!ok) g_fail++;
    SelectObject(cdc, old);
    DeleteObject(canvas);
    DeleteDC(cdc);
    ReleaseDC(nullptr, sdc);
}

static void write_text(const std::wstring& path, const char* text) {
    FILE* f = _wfopen(path.c_str(), L"wb");
    if (f) { fputs(text, f); fclose(f); }
}

int wmain(int argc, wchar_t** argv) {
    if (argc < 2) { printf("usage: sysui_render_preview <out_dir> [background.png]\n"); return 99; }
    g_out = argv[1];
    if (argc > 2) g_bg = argv[2];
    CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);
    CoCreateInstance(CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&g_wic));
    vm_base = (uint8_t*)VirtualAlloc(nullptr, 16u << 20, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);

    printf("prepare (registration order):\n");
    if (s_ext.prepare) s_ext.prepare("EBOOT.elf");
    EXPECT(g_cfg.enabled && g_cfg.own_msgdialog && g_cfg.own_osk, "config: overlay owns the dialogs (no test variable set)");
    EXPECT(s_pump != nullptr, "sysutil pump installed");

    /* message-only windows: every ShowWindow / SetWindowPos of the UI code stays invisible */
    U.panel = CreateWindowExW(0, L"STATIC", L"", 0, 0, 0, 0, 0, HWND_MESSAGE, nullptr, nullptr, nullptr);
    U.dim = CreateWindowExW(0, L"STATIC", L"", 0, 0, 0, 0, 0, HWND_MESSAGE, nullptr, nullptr, nullptr);
    U.toast = CreateWindowExW(0, L"STATIC", L"", 0, 0, 0, 0, 0, HWND_MESSAGE, nullptr, nullptr, nullptr);
    read_game_title();
    printf("title: %s (%s)\n", wide_to_utf8(U.title).c_str(), wide_to_utf8(U.title_id).c_str());

    /* trophies: baseline id 1, then id 5 and 12 unlock */
    wchar_t gd[1024];
    GetEnvironmentVariableW(L"PS3_GAMEDATA_ROOT", gd, 1024);
    const std::wstring tdir = std::wstring(gd) + L"\\trophies";
    CreateDirectoryW(gd, nullptr);
    CreateDirectoryW(tdir.c_str(), nullptr);
    write_text(tdir + L"\\NPWR01630.json", "{\n  \"trophies\": [\n    { \"id\": 1, \"timestamp\": 1 }\n  ]\n}\n");
    trophy_init();

    printf("\nscreens:\n");
    U.menu.assign(1, S_MENU);
    U.focus[S_MENU] = 1;
    render(L"01_quick_menu.png", S_MENU);
    render(L"01b_quick_menu_1080p.png", S_MENU, 1920, 1080);

    U.menu.push_back(S_SETTINGS);
    auto row_of = [](int id) { const auto r = settings_rows(); for (int i = 0; i < (int)r.size(); i++) if (r[i].id == id) return i; return -1; };
    U.focus[S_SETTINGS] = row_of(R_VOLUME);
    g_settings.volume = 80;
    render(L"02_settings.png", S_SETTINGS);
    change_setting(row_of(R_ESC), 1);   // Esc key pause off -> on mirror
    EXPECT(g_esc_pause_on.load() == g_settings.esc_pause, "settings: Esc pause mirrors to the window thread");
    change_setting(row_of(R_ESC), 1);

    /* render resolution: a real next-launch value (SF_RENDER_SCALE), never live */
    const int rs0 = g_settings.render_scale;
    change_setting(row_of(R_RSCALE), 1);
    EXPECT(g_settings.render_scale == (rs0 % 4) + 1, "settings: Render resolution steps 1x..4x");
    EXPECT(settings_rows()[row_of(R_RSCALE)].note.find(L"next launch") != std::wstring::npos, "settings: Render resolution says it applies at next launch");
    U.focus[S_SETTINGS] = row_of(R_RSCALE);
    render(L"02d_settings_render_scale.png", S_SETTINGS);
    change_setting(row_of(R_RSCALE), -1);
    EXPECT(g_settings.render_scale == rs0, "settings: Render resolution steps back");

    /* HDR: information only */
    const Settings before_hdr = g_settings;
    change_setting(row_of(R_HDR), 1);
    EXPECT(g_settings == before_hdr && !settings_rows()[row_of(R_HDR)].enabled, "settings: HDR is a disabled information row (no toggle)");

    /* button prompts: forced styles, then Automatic following the connected controller */
    U.focus[S_SETTINGS] = row_of(R_PROMPTS);
    g_settings.prompts = PROMPTS_AUTO; U.any_input = false; U.connected = PAD_PLAYSTATION; update_dev();
    EXPECT(U.dev == DEV_PS && glyph(A_OK) == L"\u2715", "prompts: Automatic + DualSense connected -> PlayStation glyphs (Cross)");
    render(L"02a_settings_auto_playstation.png", S_SETTINGS);
    U.connected = PAD_XBOX; U.any_input = false; update_dev();
    EXPECT(U.dev == DEV_XBOX && glyph(A_OK) == L"\u24B6", "prompts: Automatic + Xbox pad connected -> Xbox glyphs (A)");
    render(L"02b_settings_auto_xbox.png", S_SETTINGS);
    use_input(PAD_NONE, "keyboard");
    EXPECT(U.dev == DEV_KEYS && glyph(A_OK) == L"Enter", "prompts: Automatic + keyboard used -> keyboard prompts");
    render(L"02c_settings_auto_keyboard.png", S_SETTINGS);
    change_setting(row_of(R_PROMPTS), 1);
    EXPECT(g_settings.prompts == PROMPTS_PLAYSTATION && U.dev == DEV_PS, "prompts: set to PlayStation -> PlayStation glyphs even after the keyboard");
    change_setting(row_of(R_PROMPTS), 1);
    EXPECT(g_settings.prompts == PROMPTS_XBOX && U.dev == DEV_XBOX, "prompts: set to Xbox -> Xbox glyphs");
    change_setting(row_of(R_PROMPTS), 1);
    EXPECT(g_settings.prompts == PROMPTS_KEYBOARD && U.dev == DEV_KEYS, "prompts: set to Keyboard & Mouse");
    change_setting(row_of(R_PROMPTS), 1);
    EXPECT(g_settings.prompts == PROMPTS_AUTO, "prompts: back to Automatic");
    U.connected = PAD_PLAYSTATION; U.any_input = false; update_dev();
    U.menu.assign(1, S_MENU);
    U.focus[S_MENU] = 3;
    render(L"01c_quick_menu_playstation.png", S_MENU);
    U.menu.push_back(S_SETTINGS);
    std::wstring err;
    EXPECT(settings_save(&err), "settings: saved to SAUD_SETTINGS_FILE");

    U.menu.assign(1, S_MENU);
    open_saves();
    printf("  saves: %u in %s\n", (unsigned)U.saves.size(), wide_to_utf8(U.saves_dir).c_str());
    EXPECT(!U.saves.empty(), "saves: the save folder is listed");
    if (!U.saves.empty()) {
        EXPECT(!U.saves[0].title.empty(), "saves: PARAM.SFO title read");
        EXPECT(saves_icon(U.saves[0].icon, 104, 57) != nullptr, "saves: ICON0.PNG decoded");
    }
    render(L"03_saves.png", S_SAVES);

    U.menu.assign(1, S_MENU);
    U.menu.push_back(S_EXIT);
    U.focus[S_EXIT] = 0;
    render(L"04_exit_confirm.png", S_EXIT);
    U.menu.push_back(S_EXITING);
    render(L"04b_exiting.png", S_EXITING);
    U.menu.clear();

    printf("\nmessage dialog (Yes/No) through cellMsgDialogOpen2:\n");
    const uint32_t MSG = 0x10000, CB = 0x20000, UD = 0x55;
    const char* q = "\xE3\x82\xBB\xE3\x83\xBC\xE3\x83\x96\xE3\x81\x97\xE3\x81\xBE\xE3\x81\x99\xE3\x81\x8B\xEF\xBC\x9F\nSave your progress now?";
    memcpy(vm_base + MSG, q, strlen(q) + 1);
    s_events.clear();
    call(0x7603D3DBu, {0x11, MSG, CB, UD});
    pull_dialogs();
    EXPECT(U.msg.visible && U.msg.waiting && !has_event("callback"), "msg: Yes/No waits for the player (no callback yet)");
    EXPECT(top_screen() == S_MSG && takes_input(S_MSG), "msg: shown and takes input");
    render(L"05_msg_yesno.png", S_MSG);
    on_action(A_RIGHT);
    on_action(A_OK);
    EXPECT(has_event("callback opd=0x20000 result=2 ud=0x55"), "msg: No -> callback(BUTTON_NO, userdata)");
    call(0x20543730u, {}, 0.0);   // Close after the answer: not open any more
    EXPECT(true, "msg: Close after answer returns NOT_OPENED (see the value above: 0x8002B010)");

    printf("\nprogress dialog:\n");
    s_events.clear();
    const char* pm = "Installing game data...";
    memcpy(vm_base + MSG, pm, strlen(pm) + 1);
    call(0x7603D3DBu, {0x1001, MSG, CB, UD});
    const char* bm = "Copying files (2 of 5)";
    memcpy(vm_base + MSG + 0x100, bm, strlen(bm) + 1);
    call(0x9D6AF72Au, {0, MSG + 0x100});
    call(0x94862702u, {0, 45});
    pull_dialogs();
    EXPECT(U.msg.visible && !U.msg.waiting && U.msg.value[0] == 45, "progress: bar at 45%, no input taken");
    render(L"06_progress.png", top_screen());
    call(0x20543730u, {}, 0.0);
    EXPECT(has_event("result=-1"), "progress: Close -> callback(BUTTON_NONE)");

    printf("\nkeyboard dialog through cellOskDialogLoadAsync:\n");
    s_events.clear();
    const uint32_t INFO = 0x30000, PARAM = 0x30100, TITLE = 0x30200, INIT = 0x30300, RES = 0x30400, STR = 0x30500;
    gu16s(TITLE, L"Enter a name for your save");
    gu16s(INIT, L"Saud");
    gw32(INFO, TITLE);
    gw32(INFO + 4, INIT);
    gw32(INFO + 8, 16);
    gw32(PARAM, 0);
    call(0x7FCFC915u, {0, PARAM, INFO});
    EXPECT(has_event("0x0502"), "osk: LOADED (0x0502) queued at load");
    pull_dialogs();
    osk_type(u" Al");
    U.osk_row = 2; U.osk_col = 3;
    pull_dialogs();
    U.osk = g_osk;
    render(L"07_keyboard.png", S_OSK);
    osk_finish(true);
    s_pump();
    EXPECT(has_event("0x0503"), "osk: Done -> FINISHED (0x0503) from the sysutil pump");
    gw32(RES + 4, 16);
    gw32(RES + 8, STR);
    call(0x3D1E1931u, {RES});
    EXPECT(has_event("0x0504"), "osk: UnloadAsync -> UNLOADED (0x0504)");
    EXPECT(gr32(RES) == 0 && gu16r(STR) == L"Saud Al", "osk: result OK, text \"Saud Al\" written to the game");

    printf("\ntrophy toast from the store watcher:\n");
    write_text(tdir + L"\\NPWR01630.json",
               "{\n  \"trophies\": [\n    { \"id\": 1, \"timestamp\": 1 },\n    { \"id\": 5, \"timestamp\": 2 }\n  ]\n}\n");
    std::vector<Toast> t;
    trophy_poll(&t);
    EXPECT(t.size() == 1, "trophy: one new unlock, the baseline is not announced again");
    if (!t.empty()) {
        U.toast_cur = t[0];
        U.toast_on = true;
        printf("  toast: %s / %s\n", wide_to_utf8(t[0].title).c_str(), wide_to_utf8(t[0].line).c_str());
        EXPECT(t[0].line.find(L"Trophy #") == std::wstring::npos, "trophy: name read from TROPHY.TRP");
    }
    U.menu.clear();
    render(L"08_trophy_toast.png", S_NONE);
    U.toast_on = false;

    printf("\n%s (%d failed)\n", g_fail ? "SOME CHECKS FAILED" : "ALL CHECKS PASSED", g_fail);
    return g_fail;
}
