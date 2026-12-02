/*
 * SAUD System UI -- HLE overrides (guest threads).
 *
 * Registered from prepare(), before the HLE pack and the SDK modules register theirs. The
 * context-handler table is searched first-registered-first, so these take the NID. They are only
 * registered when the overlay owns the service (see decide_config): with a test answer set
 * (MSGDIALOG_ANSWER, OSK_AUTO_TEXT, ...) nothing here is registered and the old headless handlers
 * answer exactly as before.
 *
 * Return codes, log lines and callback order mirror libs/system/cellMsgDialog.c and the HLE pack's
 * sf-osk so a title sees the same API; only the answer now comes from the player.
 */
#include "sysui.h"
#include "ppu_context.h"

#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern "C" {
extern uint8_t* vm_base;
void ps3_hle_register_ctx(uint32_t nid, const char* name, void (*fn)(ppu_context*));
int ps3_hle_has(uint32_t nid);
void cellSysutilQueueEvent(int slot, uint32_t status, uint32_t param);
int32_t cellSysutilQueueGuestCallback(uint32_t opd, uint64_t arg0, uint64_t arg1);
void cellSysutil_set_osk_pump(void (*pump)(void));
int32_t cellPadGetData(uint32_t port_no, void* data_guest);   // runtime layer (guest EA as pointer)
}

namespace sysui {

std::mutex g_dlg_mu;
MsgState g_msg;
OskState g_osk;

/* --------------------------------------------------------------------------- guest memory (BE) */
static inline uint8_t* gp(uint32_t ea) { return vm_base + ea; }
static inline uint16_t r16(uint32_t ea) { const uint8_t* p = gp(ea); return (uint16_t)((p[0] << 8) | p[1]); }
static inline uint32_t r32(uint32_t ea) { const uint8_t* p = gp(ea); return ((uint32_t)p[0] << 24) | (p[1] << 16) | (p[2] << 8) | p[3]; }
static inline void w16(uint32_t ea, uint16_t v) { uint8_t* p = gp(ea); p[0] = (uint8_t)(v >> 8); p[1] = (uint8_t)v; }
static inline void w32(uint32_t ea, uint32_t v) { uint8_t* p = gp(ea); p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v; }

static std::string guest_cstr(uint32_t ea, size_t max) {
    std::string s;
    if (!ea || !vm_base) return s;
    const char* p = (const char*)gp(ea);
    for (size_t i = 0; i < max && p[i]; i++) s += p[i];
    return s;
}
static std::u16string guest_u16(uint32_t ea, size_t max) {
    std::u16string s;
    if (!ea || !vm_base) return s;
    for (size_t i = 0; i < max; i++) {
        uint16_t c = r16(ea + 2 * (uint32_t)i);
        if (!c) break;
        s += (char16_t)c;
    }
    return s;
}
static uint64_t now_ms() { return GetTickCount64(); }

/* ------------------------------------------------------------------------------- cellPadGetData */
static std::mutex s_pad_mu;
static uint8_t s_pad_last[8][132];    // last full report per port (raw, before any change)
static int32_t s_pad_last_len[8];
static std::atomic<uint64_t> s_hold_since{0};
static std::atomic<bool> s_esc_release{false};

static void hle_pad_get_data(ppu_context* c) {
    const uint32_t port = (uint32_t)c->gpr[3], ea = (uint32_t)c->gpr[4];
    const int32_t rc = cellPadGetData(port, (void*)(uintptr_t)ea);
    c->gpr[3] = (uint64_t)(int64_t)rc;
    if (rc != 0 || !ea || port >= 8) return;

    uint8_t* d = gp(ea);
    int32_t len = (int32_t)r32(ea);
    const bool capture = g_capture.load(std::memory_order_relaxed);
    bool hold = g_hold_release.load(std::memory_order_relaxed);
    const int esc = (port == 0) ? g_esc_start.load(std::memory_order_relaxed) : 0;
    const bool esc_release = (port == 0) && s_esc_release.load(std::memory_order_relaxed);
    if (!capture && !hold && !esc && !esc_release) {
        if (len > 0 && len <= 64) {   // remember the latest full report for the cases below
            std::lock_guard<std::mutex> lk(s_pad_mu);
            memcpy(s_pad_last[port], d, 132);
            s_pad_last_len[port] = len;
        }
        return;
    }

    std::lock_guard<std::mutex> lk(s_pad_mu);
    if (len > 0 && len <= 64) {
        memcpy(s_pad_last[port], d, 132);
        s_pad_last_len[port] = len;
    }
    const int32_t full = s_pad_last_len[port] > 0 ? s_pad_last_len[port] : 24;
    /* A report with len 0 means "nothing changed": the title keeps what it saw last. To hold the
     * game neutral (or press START) the report has to be a full one. */
    if (len <= 0) {
        const bool seen = s_pad_last_len[port] > 0;
        memcpy(d, s_pad_last[port], 132);
        w32(ea, (uint32_t)full);
        if (!seen) pad_neutralize(d);   // no real report yet: zeros would mean sticks pushed up-left
    }
    if (hold && !capture) {
        const uint16_t raw = pad_digital(s_pad_last[port]);
        const uint64_t since = s_hold_since.load();
        if (raw == 0 || (since && now_ms() - since > 3000)) {   // released (or a stuck key): give the pad back
            g_hold_release.store(false);
            hold = false;
        }
    }
    if (capture || hold) {
        pad_neutralize(d);
        return;
    }
    if (esc > 0) {
        pad_or_digital(d, 0x0008);   // DIGITAL1 START
        if (g_esc_start.fetch_sub(1) == 1) {
            s_esc_release.store(true);
            log("Esc: START given to the game (held for %d pad reads, then released)", 6);
        }
        return;
    }
    if (esc_release) s_esc_release.store(false);   // this full report (without START) releases it
}

void hold_until_release() {
    s_hold_since.store(now_ms());
    g_hold_release.store(true);
}

/* --------------------------------------------------------------------------------- cellMsgDialog */
enum { BTN_NONE = -1, BTN_YES = 1, BTN_NO = 2, BTN_ESCAPE = 3 };
static const uint32_t MSG_NOT_OPENED = 0x8002B010u;   // CELL_MSGDIALOG_ERROR_DIALOG_NOT_OPENED
static const uint32_t MSG_PARAM = 0x8002B001u;        // CELL_MSGDIALOG_ERROR_PARAM

static unsigned nobutton_grace_ms() {
    static int ms = -1;
    if (ms < 0) {
        const char* e = getenv("MSGDIALOG_AUTODISMISS_MS");
        ms = e ? atoi(e) : 2000;
        if (ms < 0) ms = 0;
    }
    return (unsigned)ms;
}
static bool nobutton_waits() {
    static int w = -1;
    if (w < 0) w = getenv("MSGDIALOG_NOBUTTON_WAITS") ? 1 : 0;
    return w != 0;
}
static void queue_msg_cb(uint32_t cb, int32_t result, uint32_t ud) {
    if (cb) cellSysutilQueueGuestCallback(cb, (uint64_t)(int64_t)result, (uint64_t)ud);
}

static void hle_msg_open2(ppu_context* c) {
    const uint32_t type = (uint32_t)c->gpr[3], msg_ea = (uint32_t)c->gpr[4];
    const uint32_t cb = (uint32_t)c->gpr[5], ud = (uint32_t)c->gpr[6];
    const std::string msg = guest_cstr(msg_ea, 4096);
    printf("[cellMsgDialog] Open2(type=0x%08X, msg='%s')\n", type, msg_ea ? msg.c_str() : "<null>");

    const uint32_t button_type = type & 0x30;
    const bool progress = (type & 0xF000) != 0;
    const bool no_buttons = button_type == 0;
    const bool waits_for_player = !progress && !no_buttons;   // Yes/No or OK
    const bool stays_open = progress || waits_for_player || (no_buttons && nobutton_waits());
    {
        std::lock_guard<std::mutex> lk(g_dlg_mu);
        if (g_msg.open) printf("[cellMsgDialog] WARNING: dialog already open, closing previous\n");
        g_msg.serial++;
        g_msg.visible = true;
        g_msg.open = stays_open;
        g_msg.waiting = waits_for_player;
        g_msg.type = type;
        g_msg.text = utf8_to_wide(msg);
        g_msg.cb = stays_open ? cb : 0;
        g_msg.ud = ud;
        g_msg.bars = !progress ? 0 : ((type & 0x3000) == 0x2000 ? 2 : 1);
        g_msg.value[0] = g_msg.value[1] = 0;
        g_msg.bar_msg[0].clear();
        g_msg.bar_msg[1].clear();
        g_msg.hide_at_ms = 0;
        if (no_buttons && !progress) {
            /* held open (MSGDIALOG_NOBUTTON_WAITS): dismissed after the grace period, 0 = never;
             * reported dismissed at once (the default): only the text stays up, for the grace period */
            const unsigned g = nobutton_grace_ms();
            if (nobutton_waits()) g_msg.hide_at_ms = g ? now_ms() + g : 0;
            else g_msg.hide_at_ms = now_ms() + (g ? g : 2000);
        }
    }
    if (waits_for_player) {
        printf("[cellMsgDialog] %s dialog shown by the SAUD System UI (waits for the player)\n",
               button_type == 0x10 ? "Yes/No" : "OK");
    } else if (progress) {
        printf("[cellMsgDialog] Progress bar dialog opened (waits for Close/Abort)\n");
    } else if (nobutton_waits()) {
        printf("[cellMsgDialog] No-button dialog opened (waits for Close/Abort)\n");
    } else {
        /* The runtime's default for a notice: report it dismissed at once (see cellMsgDialog.c for
         * why). The overlay still shows the text until the title closes it or the grace period ends. */
        printf("[cellMsgDialog] Auto-responding: NONE (no buttons)\n");
        queue_msg_cb(cb, BTN_NONE, ud);
    }
    fflush(stdout);
    ui_post(WM_SYSUI_REFRESH);
    c->gpr[3] = 0;
}

static void hle_msg_close(ppu_context* c) {
    const double delay = c->fpr[1];
    printf("[cellMsgDialog] Close(delay=%.1f ms)\n", delay);
    uint32_t cb = 0, ud = 0;
    bool was_open;
    {
        std::lock_guard<std::mutex> lk(g_dlg_mu);
        was_open = g_msg.open;
        if (was_open) { cb = g_msg.cb; ud = g_msg.ud; }
        g_msg.open = false;
        g_msg.waiting = false;
        g_msg.cb = 0;
        if (g_msg.visible) {
            const double d = (delay > 0 && delay < 5000) ? delay : 0;
            g_msg.hide_at_ms = now_ms() + (uint64_t)d;
            g_msg.serial++;
        }
    }
    ui_post(WM_SYSUI_REFRESH);
    if (!was_open) { c->gpr[3] = MSG_NOT_OPENED; return; }
    queue_msg_cb(cb, BTN_NONE, ud);
    c->gpr[3] = 0;
}

static void hle_msg_abort(ppu_context* c) {
    printf("[cellMsgDialog] Abort()\n");
    {
        std::lock_guard<std::mutex> lk(g_dlg_mu);
        g_msg.open = false;
        g_msg.waiting = false;
        g_msg.cb = 0;
        g_msg.visible = false;
        g_msg.serial++;
    }
    ui_post(WM_SYSUI_REFRESH);
    c->gpr[3] = 0;
}

static void hle_msg_bar_msg(ppu_context* c) {
    const uint32_t idx = (uint32_t)c->gpr[3], ea = (uint32_t)c->gpr[4];
    if (idx >= 2) { c->gpr[3] = MSG_PARAM; return; }
    std::lock_guard<std::mutex> lk(g_dlg_mu);
    if (!g_msg.open) { c->gpr[3] = MSG_NOT_OPENED; return; }
    if (ea) {
        const std::string m = guest_cstr(ea, 255);
        g_msg.bar_msg[idx] = utf8_to_wide(m);
        g_msg.serial++;
        printf("[cellMsgDialog] ProgressBar[%u] msg='%s'\n", idx, m.c_str());
        ui_post(WM_SYSUI_REFRESH);
    }
    c->gpr[3] = 0;
}
static void hle_msg_bar_reset(ppu_context* c) {
    const uint32_t idx = (uint32_t)c->gpr[3];
    if (idx >= 2) { c->gpr[3] = MSG_PARAM; return; }
    std::lock_guard<std::mutex> lk(g_dlg_mu);
    if (!g_msg.open) { c->gpr[3] = MSG_NOT_OPENED; return; }
    g_msg.value[idx] = 0;
    g_msg.serial++;
    printf("[cellMsgDialog] ProgressBar[%u] reset to 0%%\n", idx);
    ui_post(WM_SYSUI_REFRESH);
    c->gpr[3] = 0;
}
static void hle_msg_bar_inc(ppu_context* c) {
    const uint32_t idx = (uint32_t)c->gpr[3], delta = (uint32_t)c->gpr[4];
    if (idx >= 2) { c->gpr[3] = MSG_PARAM; return; }
    std::lock_guard<std::mutex> lk(g_dlg_mu);
    if (!g_msg.open) { c->gpr[3] = MSG_NOT_OPENED; return; }
    uint32_t v = g_msg.value[idx] + delta;
    g_msg.value[idx] = v > 100 ? 100 : v;
    g_msg.serial++;
    printf("[cellMsgDialog] ProgressBar[%u] = %u%%\n", idx, g_msg.value[idx]);
    ui_post(WM_SYSUI_REFRESH);
    c->gpr[3] = 0;
}

/* UI thread: the player pressed a button of a Yes/No or OK dialog. */
void msg_answer(int button) {
    uint32_t cb = 0, ud = 0, type = 0;
    {
        std::lock_guard<std::mutex> lk(g_dlg_mu);
        if (!g_msg.open || !g_msg.waiting) return;
        cb = g_msg.cb;
        ud = g_msg.ud;
        type = g_msg.type;
        g_msg.open = false;
        g_msg.waiting = false;
        g_msg.visible = false;
        g_msg.cb = 0;
        g_msg.serial++;
    }
    log("msg dialog answered: %s", button == BTN_YES ? (type & 0x20 ? "OK" : "YES") : button == BTN_NO ? "NO" : "ESCAPE");
    printf("[cellMsgDialog] Answered by the player: %d\n", button);
    fflush(stdout);
    queue_msg_cb(cb, button, ud);
}

/* No-button dialog held open with MSGDIALOG_NOBUTTON_WAITS: dismissed after the grace period, like
 * cellMsgDialog_tick does for the runtime's own dialog. Runs in the sysutil pump (guest thread). */
static void msg_tick() {
    uint32_t cb = 0, ud = 0;
    {
        std::lock_guard<std::mutex> lk(g_dlg_mu);
        if (!g_msg.open || g_msg.waiting || g_msg.bars || !g_msg.hide_at_ms || now_ms() < g_msg.hide_at_ms) return;
        cb = g_msg.cb;
        ud = g_msg.ud;
        g_msg.open = false;
        g_msg.visible = false;
        g_msg.cb = 0;
        g_msg.serial++;
    }
    printf("[cellMsgDialog] no-button dialog auto-dismissed after %u ms\n", nobutton_grace_ms());
    queue_msg_cb(cb, BTN_NONE, ud);
    ui_post(WM_SYSUI_REFRESH);
}

/* --------------------------------------------------------------------------------- cellOskDialog */
static const uint32_t OSK_ERR_NOT_LOADED = 0x8002B304u, OSK_ERR_LOADED = 0x8002B305u;
enum { OSK_OK = 0, OSK_CANCELED = 1, OSK_ABORT = 2, OSK_NO_TEXT = 3 };

static void osk_queue_all(uint32_t status) {
    for (int slot = 0; slot < 4; slot++) cellSysutilQueueEvent(slot, status, 0);
}

static void osk_write_result(uint32_t res, int result, const std::u16string& text) {
    if (!res) return;
    uint32_t cap = r32(res + 4);
    if (cap == 0 || cap > 512) cap = 512;
    const uint32_t n = (uint32_t)(text.size() < cap ? text.size() : cap);
    w32(res + 0, (uint32_t)result);
    w32(res + 4, n);
    const uint32_t str = r32(res + 8);
    if (str) {
        for (uint32_t i = 0; i < n; i++) w16(str + 2 * i, (uint16_t)text[i]);
        w16(str + 2 * n, 0);
    }
}

static void sysutil_pump() {
    if (g_cfg.own_msgdialog) msg_tick();
    if (!g_cfg.own_osk) return;
    bool fin = false;
    {
        std::lock_guard<std::mutex> lk(g_dlg_mu);
        if (g_osk.finished_pending) { g_osk.finished_pending = false; fin = true; }
    }
    if (fin) {
        osk_queue_all(0x0503);   // CELL_SYSUTIL_OSKDIALOG_FINISHED
        log("osk: FINISHED queued");
    }
}

static void hle_osk_load(ppu_context* c) {
    const uint32_t param = (uint32_t)c->gpr[4], info = (uint32_t)c->gpr[5];
    std::lock_guard<std::mutex> lk(g_dlg_mu);
    if (g_osk.loaded) { c->gpr[3] = OSK_ERR_LOADED; return; }
    const uint32_t msg = info ? r32(info + 0) : 0, init = info ? r32(info + 4) : 0;
    uint32_t limit = info ? r32(info + 8) : 0;
    if (limit == 0 || limit > 512) limit = 512;
    const uint32_t allow = param ? r32(param + 0) : 0, first = param ? r32(param + 4) : 0;
    const uint32_t prohibit = param ? r32(param + 16) : 0;
    const uint32_t NUMERAL = 0x08000000u, NUMERAL_FW = 0x04000000u, PASSWORD = 0x20000000u;

    g_osk.serial++;
    g_osk.loaded = true;
    g_osk.visible = true;
    g_osk.finished_pending = false;
    g_osk.result = OSK_OK;
    g_osk.title = msg ? std::wstring((const wchar_t*)guest_u16(msg, 256).c_str()) : std::wstring();
    g_osk.initial = guest_u16(init, limit);
    g_osk.edit = OskText();
    g_osk.edit.limit = limit;
    g_osk.edit.no_space = (prohibit & 0x1) != 0;
    g_osk.edit.digits_only = (allow && !(allow & ~(NUMERAL | NUMERAL_FW))) || (!allow && (first == NUMERAL || first == NUMERAL_FW));
    g_osk.password = (allow & PASSWORD) || first == PASSWORD;
    g_osk.dimmer = true;
    g_osk.edit.text = g_osk.initial;
    g_osk.edit.caret = g_osk.edit.text.size();

    fprintf(stderr, "[saud-sysui] osk: LoadAsync limit=%u panels=0x%08X prohibit=0x%X%s%s -> keyboard shown (LOADED queued)\n",
            limit, allow, prohibit, g_osk.edit.digits_only ? " digits" : "", g_osk.password ? " password" : "");
    osk_queue_all(0x0502);   // CELL_SYSUTIL_OSKDIALOG_LOADED
    ui_post(WM_SYSUI_REFRESH);
    c->gpr[3] = 0;
}

static void hle_osk_unload(ppu_context* c) {
    const uint32_t res = (uint32_t)c->gpr[3];
    int result;
    std::u16string text;
    {
        std::lock_guard<std::mutex> lk(g_dlg_mu);
        if (!g_osk.loaded) { c->gpr[3] = OSK_ERR_NOT_LOADED; return; }
        if (g_osk.visible) {   // the title took it down before the player finished
            g_osk.visible = false;
            g_osk.result = OSK_ABORT;
        }
        result = g_osk.result;
        text = (result == OSK_CANCELED || result == OSK_ABORT) ? g_osk.initial : g_osk.edit.text;
        g_osk.loaded = false;
        g_osk.finished_pending = false;
        g_osk.serial++;
    }
    osk_write_result(res, result, text);
    fprintf(stderr, "[saud-sysui] osk: UnloadAsync -> result %d, %u chars (UNLOADED queued)\n", result, (unsigned)text.size());
    osk_queue_all(0x0504);   // CELL_SYSUTIL_OSKDIALOG_UNLOADED
    ui_post(WM_SYSUI_REFRESH);
    c->gpr[3] = 0;
}

static void hle_osk_get_text(ppu_context* c) {
    const uint32_t res = (uint32_t)c->gpr[3];
    int result;
    std::u16string text;
    {
        std::lock_guard<std::mutex> lk(g_dlg_mu);
        result = g_osk.visible ? OSK_OK : g_osk.result;
        text = g_osk.edit.text;
    }
    osk_write_result(res, result, text);
    c->gpr[3] = 0;
}

static void hle_osk_abort(ppu_context* c) {
    {
        std::lock_guard<std::mutex> lk(g_dlg_mu);
        if (!g_osk.loaded) { c->gpr[3] = OSK_ERR_NOT_LOADED; return; }
        g_osk.visible = false;
        g_osk.result = OSK_ABORT;
        g_osk.finished_pending = false;
        g_osk.serial++;
    }
    fprintf(stderr, "[saud-sysui] osk: Abort (FINISHED queued)\n");
    osk_queue_all(0x0503);
    ui_post(WM_SYSUI_REFRESH);
    c->gpr[3] = 0;
}

static void hle_osk_disable_dimmer(ppu_context* c) {
    {
        std::lock_guard<std::mutex> lk(g_dlg_mu);
        g_osk.dimmer = false;
    }
    c->gpr[3] = 0;
}

/* UI thread: Done or Cancel. FINISHED goes out from the sysutil pump, on the guest thread. */
void osk_finish(bool ok) {
    std::lock_guard<std::mutex> lk(g_dlg_mu);
    if (!g_osk.loaded || !g_osk.visible) return;
    g_osk.visible = false;
    g_osk.result = ok ? (g_osk.edit.text.empty() ? OSK_NO_TEXT : OSK_OK) : OSK_CANCELED;
    g_osk.finished_pending = true;
    g_osk.serial++;
    log("osk: %s (%u chars)", ok ? "Done" : "Cancel", (unsigned)g_osk.edit.text.size());
}

/* ------------------------------------------------------------------------------------ register */
void hle_register_overrides() {
    if (g_cfg.wrap_pad) ps3_hle_register_ctx(0x8B72CDA1u, "cellPadGetData[saud-sysui]", hle_pad_get_data);
    if (g_cfg.own_msgdialog) {
        ps3_hle_register_ctx(0x7603D3DBu, "cellMsgDialogOpen2[saud-sysui]", hle_msg_open2);
        ps3_hle_register_ctx(0xF81ECA25u, "cellMsgDialogOpen[saud-sysui]", hle_msg_open2);
        ps3_hle_register_ctx(0x20543730u, "cellMsgDialogClose[saud-sysui]", hle_msg_close);
        ps3_hle_register_ctx(0x62B0F803u, "cellMsgDialogAbort[saud-sysui]", hle_msg_abort);
        ps3_hle_register_ctx(0x9D6AF72Au, "cellMsgDialogProgressBarSetMsg[saud-sysui]", hle_msg_bar_msg);
        ps3_hle_register_ctx(0x7BC2C8A8u, "cellMsgDialogProgressBarReset[saud-sysui]", hle_msg_bar_reset);
        ps3_hle_register_ctx(0x94862702u, "cellMsgDialogProgressBarInc[saud-sysui]", hle_msg_bar_inc);
    }
    if (g_cfg.own_osk) {
        ps3_hle_register_ctx(0x7FCFC915u, "cellOskDialogLoadAsync[saud-sysui]", hle_osk_load);
        ps3_hle_register_ctx(0x3D1E1931u, "cellOskDialogUnloadAsync[saud-sysui]", hle_osk_unload);
        ps3_hle_register_ctx(0x1D99C3EEu, "cellOskDialogGetInputText[saud-sysui]", hle_osk_get_text);
        ps3_hle_register_ctx(0xB6D84526u, "cellOskDialogAbort[saud-sysui]", hle_osk_abort);
        ps3_hle_register_ctx(0x41F20828u, "cellOskDialogDisableDimmer[saud-sysui]", hle_osk_disable_dimmer);
    }
    if (g_cfg.own_msgdialog || g_cfg.own_osk) cellSysutil_set_osk_pump(sysutil_pump);
    log("hle: pad wrapper %s, message dialogs %s, keyboard dialog %s", g_cfg.wrap_pad ? "on" : "off",
        g_cfg.own_msgdialog ? "overlay" : "headless", g_cfg.own_osk ? "overlay" : "headless");
}

/* The context table holds 256 handlers; the overlay's go in first, so a full table would drop the
 * last ones the runtime registers. cellFsAioCancel is the last registration of ppu_fs. */
bool hle_check_table() {
    const bool ok = ps3_hle_has(0x7F13FC8Cu) != 0;
    if (!ok) log("WARNING: the HLE context table looks full (cellFsAioCancel missing); run with SAUD_SYSTEM_UI=0 and report it");
    return ok;
}

}  // namespace sysui
