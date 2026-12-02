/*
 * SAUD System UI -- internal interface shared by the module's sources.
 *
 * Thread map:
 *   guest threads  : HLE overrides (sysui_hle.cpp). Short mutex hand-over of dialog state, PostMessage.
 *   window thread  : the backend's frame clock (frame_poll + the game-window subclass). Atomics and
 *                    PostMessage only; never waits on the UI thread.
 *   UI thread      : owns every overlay window and all drawing (sysui_ui.cpp). Never sends a message
 *                    to the game window and never touches the swap chain.
 */
#ifndef SAUD_SYSUI_H
#define SAUD_SYSUI_H

#include <stdint.h>
#include <stddef.h>
#include <atomic>
#include <map>
#include <mutex>
#include <string>
#include <vector>

namespace sysui {

/* ------------------------------------------------------------------ pure logic (sysui_logic.cpp) */
struct Config {
    bool enabled = false;        // module running (built in, SAUD_SYSTEM_UI not 0/off)
    bool test_mode = false;      // an automated test drives the game
    bool own_msgdialog = false;  // cellMsgDialog drawn by the overlay
    bool own_osk = false;        // cellOskDialog handled by the overlay
    bool wrap_pad = false;       // cellPadGetData wrapper registered
    bool settings_on = false;    // saud_settings.ini read and applied
    std::string why;             // one log line
};
typedef const char* (*EnvGet)(const char* name);
Config decide_config(EnvGet get);

struct Settings {
    int display_mode = 0;   // 0 windowed, 1 borderless fullscreen            (live)
    int window_w = 1280;    // windowed client size, physical pixels           (live)
    int window_h = 720;
    int vsync = 1;          // D3D12_VSYNC (0 = off)                            (next launch)
    int fps_cap = 60;       // FPS_CAP: 30, 60, 0 = unlimited                   (next launch)
    int volume = 100;       // master volume 0..100, Windows audio session     (live)
    int esc_pause = 1;      // Esc (menu closed) presses START = game pause    (live)
    int trophy_toasts = 1;  // trophy notifications                             (live)
    int render_scale = 1;   // SF_RENDER_SCALE 1..4 (needs SF_HIDPI=1)          (next launch)
    int prompts = 0;        // overlay button prompts: PROMPTS_*                (live)
    bool operator==(const Settings& o) const;
    bool operator!=(const Settings& o) const { return !(*this == o); }
};
enum : int { PROMPTS_AUTO = 0, PROMPTS_PLAYSTATION = 1, PROMPTS_XBOX = 2, PROMPTS_KEYBOARD = 3, PROMPTS_COUNT = 4 };
std::string settings_serialize(const Settings& s);
int settings_parse(const std::string& text, Settings* out);   // -> number of keys understood

/* on-screen keyboard text model (UTF-16 code units, as the PS3 OSK) */
struct OskText {
    std::u16string text;
    size_t caret = 0;
    size_t limit = 512;
    bool no_space = false;     // CELL_OSKDIALOG_NO_SPACE
    bool digits_only = false;  // numeral panel only
    bool insert(char16_t c);
    size_t insert_text(const std::u16string& s);   // -> units inserted (paste)
    bool backspace();
    bool del();
    void left()  { if (caret > 0) caret--; }
    void right() { if (caret < text.size()) caret++; }
    void home()  { caret = 0; }
    void end()   { caret = text.size(); }
};

/* PARAM.SFO (binary PSF, or the old "KEY=VALUE" text the runtime once wrote) */
bool psf_parse(const uint8_t* p, size_t n, std::map<std::string, std::string>* strings,
               std::map<std::string, uint32_t>* ints);

/* TROPHY.TRP container + TROP*.SFM XML + the runtime's trophy store JSON */
bool trp_find(const uint8_t* p, size_t n, const char* name, size_t* off, size_t* size);
struct TrophyName { int id = -1; char type = '?'; std::string name, detail; };
std::vector<TrophyName> sfm_parse(const std::string& xml);
std::vector<int> trophy_store_ids(const std::string& json);

/* controller families, for the overlay's button prompts */
enum : int { PAD_NONE = 0, PAD_XBOX = 1, PAD_PLAYSTATION = 2, PAD_OTHER = 3 };
int pad_family_from_sdl_type(int sdl_gamepad_type);   // SDL_GamepadType (SDL3 3.4 numbering) -> PAD_*
/* which prompt style the overlay shows: forced by the setting, else (Automatic) the device last used;
 * before anything was used, the connected controller (none: keyboard). Returns PAD_* (PAD_NONE = keyboard). */
int prompt_family(int prompts_setting, int last_used_family, bool any_input_yet, int connected_family);

/* CellPadData in guest memory: s32 len, u16 button[64], big-endian */
void pad_neutralize(uint8_t* data);
uint16_t pad_digital(const uint8_t* data);              // DIGITAL1 | DIGITAL2 << 8
void pad_or_digital(uint8_t* data, uint16_t mask);      // same packing

std::wstring utf8_to_wide(const std::string& s);
std::string wide_to_utf8(const std::wstring& s);

/* ------------------------------------------------------------------ shared run-time state */
extern Config g_cfg;
extern std::atomic<bool> g_capture;        // an overlay takes input: pad held neutral, keys forwarded
extern std::atomic<bool> g_hold_release;   // keep neutral until the pad reads no button (after close)
extern std::atomic<int>  g_esc_start;      // pad reports that still carry START (Esc = game pause)
extern std::atomic<int>  g_esc_pause_on;   // setting mirror for the window thread
extern std::atomic<void*> g_game_hwnd;     // HWND of the backend window (set on the window thread)
extern std::atomic<void*> g_ui_hwnd;       // HWND of the overlay panel (message target)
extern std::atomic<bool> g_exiting;

void log(const char* fmt, ...);

/* settings (sysui_settings.cpp); the UI thread owns g_settings after start */
extern Settings g_settings;
extern Settings g_settings_saved;
extern bool g_env_vsync_locked, g_env_fps_locked, g_env_hidpi;   // the launcher set them
extern bool g_settings_file_found;        // saud_settings.ini existed at start (its window mode is applied)
extern bool g_env_rscale_locked;          // the launcher set SF_RENDER_SCALE itself
extern bool g_hidpi_by_scale;             // Render resolution > 1x: this module set SF_HIDPI=1 + SF_RENDER_SCALE
extern int  g_render_scale_boot;          // the render scale this run started with (what the backend uses)
std::wstring settings_path();
void settings_load_and_apply_env();       // prepare(): read the ini, set D3D12_VSYNC / FPS_CAP if unset
bool settings_save(std::wstring* err);

/* window mode request, applied by frame_poll on the window thread (sysui_core.cpp) */
struct WindowRequest { int mode; int w; int h; };
void request_window_mode(const WindowRequest& r);

/* dialogs shared between guest threads (HLE) and the UI thread (sysui_hle.cpp) */
struct MsgState {
    uint64_t serial = 0;       // bumps on every change
    bool visible = false;      // drawn by the overlay
    bool open = false;         // the runtime's dialog-open state (mirrors cellMsgDialog.c)
    bool waiting = false;      // Yes/No or OK waits for the player
    uint32_t type = 0;
    std::wstring text;
    uint32_t cb = 0, ud = 0;
    int bars = 0;              // progress bars (0..2)
    uint32_t value[2] = {0, 0};
    std::wstring bar_msg[2];
    uint64_t hide_at_ms = 0;   // a notice / closing progress dialog disappears then (0 = no deadline)
};
struct OskState {
    uint64_t serial = 0;
    bool loaded = false;       // between LoadAsync and UnloadAsync
    bool visible = false;      // the player can type
    std::wstring title;
    OskText edit;
    std::u16string initial;
    bool password = false;
    bool dimmer = true;
    int result = 0;            // CELL_OSKDIALOG_INPUT_FIELD_RESULT_*
    bool finished_pending = false;   // FINISHED to be queued by the sysutil pump
};
extern std::mutex g_dlg_mu;
extern MsgState g_msg;
extern OskState g_osk;
void hle_register_overrides();            // prepare()
bool hle_check_table();                   // start(): the HLE pack's late registrations are still there
void msg_answer(int button);              // UI thread: the player answered (CELL_MSGDIALOG_BUTTON_*)
void osk_finish(bool ok);                 // UI thread: Done / Cancel
void hold_until_release();                // UI thread, when an overlay stops taking input

/* game window client rectangle in physical pixels, published by the window thread */
struct GameRect { int x = 0, y = 0, w = 0, h = 0; };
GameRect game_rect();
bool game_window_mode_borderless();       // current state as applied by the window thread

/* UI thread (sysui_ui.cpp) */
void ui_start();
enum : unsigned {
    WM_SYSUI_TOGGLE = 0x8000 + 0x5A0,   // WM_APP + n
    WM_SYSUI_KEY,       // wp = vk, lp = modifier bits
    WM_SYSUI_CHAR,      // wp = UTF-16 unit
    WM_SYSUI_REFRESH,   // dialog state changed
    WM_SYSUI_GAMEWND,   // game window hooked / moved / focus changed
};
enum : unsigned { MOD_CTRL_BIT = 1, MOD_SHIFT_BIT = 2, MOD_ALT_BIT = 4 };
void ui_post(unsigned msg, uintptr_t wp = 0, intptr_t lp = 0);

/* platform (sysui_platform.cpp) */
enum : uint32_t {
    NAV_UP = 1u << 0, NAV_DOWN = 1u << 1, NAV_LEFT = 1u << 2, NAV_RIGHT = 1u << 3,
    NAV_A = 1u << 4, NAV_B = 1u << 5, NAV_X = 1u << 6, NAV_Y = 1u << 7,
    NAV_START = 1u << 8, NAV_BACK = 1u << 9, NAV_LB = 1u << 10, NAV_RB = 1u << 11, NAV_GUIDE = 1u << 12,
};
struct PadRead {
    uint32_t buttons = 0;
    int pads = 0;
    const char* kind = "";     // log text of the source of a pressed button ("" = none pressed)
    int active = 0;            // PAD_* of a controller with a button down now (PAD_NONE = none)
    int connected = 0;         // PAD_* of the connected controller (PlayStation first, then Xbox, then other)
};
PadRead pads_read();                      // XInput (with Guide) + SDL3 gamepads when SDL3.dll is loaded
int audio_set_volume(int percent);        // -> audio sessions of this process that took it (0 = none yet)
void dpi_make_thread_aware();             // per-monitor v2 for the calling thread

/* saves (sysui_saves.cpp) */
struct SaveEntry {
    std::wstring dir, path, title, subtitle, detail;
    uint64_t mtime = 0;        // FILETIME
    uint64_t bytes = 0;
    std::wstring icon;         // ICON0.PNG path, empty if none
};
std::wstring saves_root(std::wstring* note);
std::vector<SaveEntry> saves_scan(const std::wstring& root);
bool saves_backup(const SaveEntry& e, std::wstring* dest, std::wstring* err);
void* saves_icon(const std::wstring& png, int w, int h);   // HBITMAP 32bpp premultiplied, cached

/* trophies (sysui_trophy.cpp) */
struct Toast { std::wstring title, line; char type = '?'; };
void trophy_init();
void trophy_poll(std::vector<Toast>* out);

}  // namespace sysui

#endif
