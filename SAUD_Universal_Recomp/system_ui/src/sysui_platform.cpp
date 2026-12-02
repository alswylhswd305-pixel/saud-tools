/*
 * SAUD System UI -- controllers, audio session volume, DPI.
 *
 * Controllers are read here only for the overlay's own navigation (the game keeps reading them
 * through cellPad, untouched):
 *   - XInput through xinput1_4.dll from System32, using the ordinal-100 entry point
 *     (XInputGetStateEx) that also reports the Guide button;
 *   - SDL3 gamepads (PS button, DualShock/DualSense) only when the game already loaded SDL3.dll
 *     next to the exe. The overlay never loads, initialises or opens anything in SDL.
 * Each read also reports the controller family (Xbox / PlayStation / other) of a pad with a button down
 * and of the connected pads, for the overlay's automatic button prompts: XInput pads are Xbox pads;
 * an SDL3 pad's family comes from SDL_GetGamepadType (DualShock 3/4 and DualSense = PlayStation).
 */
#include "sysui.h"

#include <windows.h>
#include <mmdeviceapi.h>
#include <audiopolicy.h>

namespace sysui {

/* ---------------------------------------------------------------------------------------- XInput */
struct XGamepad { WORD wButtons; BYTE bLeftTrigger, bRightTrigger; SHORT sThumbLX, sThumbLY, sThumbRX, sThumbRY; };
struct XState { DWORD dwPacketNumber; XGamepad Gamepad; };
typedef DWORD(WINAPI* XGetState)(DWORD, XState*);

static XGetState s_xget = nullptr;
static bool s_xtried = false;
static ULONGLONG s_xnext_probe[4] = {0, 0, 0, 0};
static bool s_xconnected[4] = {false, false, false, false};

static void xinput_load() {
    if (s_xtried) return;
    s_xtried = true;
    HMODULE h = LoadLibraryExW(L"xinput1_4.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!h) h = LoadLibraryExW(L"xinput9_1_0.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!h) { log("controllers: no XInput in System32"); return; }
    s_xget = (XGetState)GetProcAddress(h, (LPCSTR)(uintptr_t)100);
    const bool ex = s_xget != nullptr;
    if (!s_xget) s_xget = (XGetState)GetProcAddress(h, "XInputGetState");
    log("controllers: XInput %s", ex ? "with Guide button" : "(no Guide button entry point)");
}

static uint32_t xinput_read(int* pads, bool* any_down) {
    xinput_load();
    if (!s_xget) return 0;
    uint32_t b = 0;
    const ULONGLONG now = GetTickCount64();
    for (DWORD i = 0; i < 4; i++) {
        if (!s_xconnected[i] && now < s_xnext_probe[i]) continue;   // a missing pad is slow to ask
        XState st{};
        if (s_xget(i, &st) != ERROR_SUCCESS) {
            s_xconnected[i] = false;
            s_xnext_probe[i] = now + 2000;
            continue;
        }
        s_xconnected[i] = true;
        (*pads)++;
        const WORD w = st.Gamepad.wButtons;
        if (w) *any_down = true;
        if (w & 0x0001) b |= NAV_UP;
        if (w & 0x0002) b |= NAV_DOWN;
        if (w & 0x0004) b |= NAV_LEFT;
        if (w & 0x0008) b |= NAV_RIGHT;
        if (w & 0x0010) b |= NAV_START;
        if (w & 0x0020) b |= NAV_BACK;
        if (w & 0x0100) b |= NAV_LB;
        if (w & 0x0200) b |= NAV_RB;
        if (w & 0x0400) b |= NAV_GUIDE;
        if (w & 0x1000) b |= NAV_A;
        if (w & 0x2000) b |= NAV_B;
        if (w & 0x4000) b |= NAV_X;
        if (w & 0x8000) b |= NAV_Y;
        const int dz = 16000;
        if (st.Gamepad.sThumbLY > dz) b |= NAV_UP;
        if (st.Gamepad.sThumbLY < -dz) b |= NAV_DOWN;
        if (st.Gamepad.sThumbLX < -dz) b |= NAV_LEFT;
        if (st.Gamepad.sThumbLX > dz) b |= NAV_RIGHT;
    }
    return b;
}

/* ------------------------------------------------------------------------------------------ SDL3 */
typedef uint32_t SDLJoystickID;
typedef SDLJoystickID*(__cdecl* SdlGetGamepads)(int*);
typedef void*(__cdecl* SdlGetGamepadFromID)(SDLJoystickID);
typedef bool(__cdecl* SdlGetGamepadButton)(void*, int);
typedef int16_t(__cdecl* SdlGetGamepadAxis)(void*, int);
typedef void(__cdecl* SdlFree)(void*);
typedef int(__cdecl* SdlGetGamepadType)(void*);   // SDL_GamepadType SDL_GetGamepadType(SDL_Gamepad*)

static struct {
    bool tried = false, ok = false;
    SdlGetGamepads get_pads;
    SdlGetGamepadFromID from_id;
    SdlGetGamepadButton button;
    SdlGetGamepadAxis axis;
    SdlFree sfree;
    SdlGetGamepadType type;   // optional: without it an SDL pad's family is unknown
    ULONGLONG next_try = 0;
} s_sdl;

static void sdl_bind() {
    if (s_sdl.ok) return;
    const ULONGLONG now = GetTickCount64();
    if (now < s_sdl.next_try) return;
    s_sdl.next_try = now + 3000;   // the game may load SDL3 after the overlay started
    HMODULE h = GetModuleHandleW(L"SDL3.dll");
    if (!h) return;
    s_sdl.get_pads = (SdlGetGamepads)GetProcAddress(h, "SDL_GetGamepads");
    s_sdl.from_id = (SdlGetGamepadFromID)GetProcAddress(h, "SDL_GetGamepadFromID");
    s_sdl.button = (SdlGetGamepadButton)GetProcAddress(h, "SDL_GetGamepadButton");
    s_sdl.axis = (SdlGetGamepadAxis)GetProcAddress(h, "SDL_GetGamepadAxis");
    s_sdl.sfree = (SdlFree)GetProcAddress(h, "SDL_free");
    s_sdl.type = (SdlGetGamepadType)GetProcAddress(h, "SDL_GetGamepadType");
    s_sdl.ok = s_sdl.get_pads && s_sdl.from_id && s_sdl.button && s_sdl.axis && s_sdl.sfree;
    log("controllers: SDL3.dll is loaded by the game, %s", s_sdl.ok ? "its gamepads are read too" : "entry points missing");
}

/* family of an SDL pad: from its type; unknown type (or no SDL_GetGamepadType) = the old rule, an SDL pad
 * that XInput does not also report is most likely a PlayStation one */
static int sdl_family(void* g, int xinput_pads) {
    const int f = s_sdl.type ? pad_family_from_sdl_type(s_sdl.type(g)) : PAD_NONE;
    if (f != PAD_NONE) return f;
    return xinput_pads ? PAD_XBOX : PAD_PLAYSTATION;
}

static uint32_t sdl_read(int* pads, int xinput_pads, int* active, int* connected) {
    sdl_bind();
    if (!s_sdl.ok) return 0;
    int n = 0;
    SDLJoystickID* ids = s_sdl.get_pads(&n);
    if (!ids) return 0;
    uint32_t b = 0;
    for (int i = 0; i < n; i++) {
        void* g = s_sdl.from_id(ids[i]);   // only gamepads the game opened; NULL otherwise
        if (!g) continue;
        (*pads)++;
        uint32_t pb = 0;
        static const struct { int sdl; uint32_t nav; } map[] = {
            {0, NAV_A}, {1, NAV_B}, {2, NAV_X}, {3, NAV_Y}, {4, NAV_BACK}, {5, NAV_GUIDE}, {6, NAV_START},
            {9, NAV_LB}, {10, NAV_RB}, {11, NAV_UP}, {12, NAV_DOWN}, {13, NAV_LEFT}, {14, NAV_RIGHT}};
        for (auto& m : map)
            if (s_sdl.button(g, m.sdl)) pb |= m.nav;
        const int16_t lx = s_sdl.axis(g, 0), ly = s_sdl.axis(g, 1);
        if (ly < -16000) pb |= NAV_UP;
        if (ly > 16000) pb |= NAV_DOWN;
        if (lx < -16000) pb |= NAV_LEFT;
        if (lx > 16000) pb |= NAV_RIGHT;
        const int fam = sdl_family(g, xinput_pads);
        if (pb && (*active == PAD_NONE || fam == PAD_PLAYSTATION)) *active = fam;
        if (*connected == PAD_NONE || fam == PAD_PLAYSTATION ||
            (fam == PAD_XBOX && *connected == PAD_OTHER)) *connected = fam;
        b |= pb;
    }
    s_sdl.sfree(ids);
    return b;
}

PadRead pads_read() {
    PadRead r;
    int xp = 0, sp = 0, s_active = PAD_NONE, s_conn = PAD_NONE;
    bool x_down = false;
    const uint32_t xb = xinput_read(&xp, &x_down);
    const uint32_t sb = sdl_read(&sp, xp, &s_active, &s_conn);
    r.buttons = xb | sb;
    r.pads = xp + sp;
    /* a pad with a button down now: a PlayStation pad seen through SDL3 wins (with SDL3 loaded, an Xbox pad can be
     * reported by both XInput and SDL3, a DualSense only by SDL3) */
    if (s_active == PAD_PLAYSTATION) { r.active = PAD_PLAYSTATION; r.kind = "controller (SDL3, PlayStation buttons)"; }
    else if (x_down) { r.active = PAD_XBOX; r.kind = "controller (XInput, Xbox buttons)"; }
    else if (s_active != PAD_NONE) {
        r.active = s_active;
        r.kind = s_active == PAD_XBOX ? "controller (SDL3, Xbox buttons)" : "controller (SDL3, other pad: A/B/X/Y positions)";
    }
    r.connected = s_conn == PAD_PLAYSTATION ? PAD_PLAYSTATION : (xp ? PAD_XBOX : s_conn);
    return r;
}

/* ----------------------------------------------------------------------------------------- audio */
/* The Windows mixer's per-application volume: every audio session of this process, on every active
 * output device. Returns how many sessions took the value (0 while the game has not opened audio). */
int audio_set_volume(int percent) {
    if (percent < 0) percent = 0;
    if (percent > 100) percent = 100;
    int hit = 0;
    IMMDeviceEnumerator* en = nullptr;
    if (FAILED(CoCreateInstance(__uuidof(MMDeviceEnumerator), nullptr, CLSCTX_ALL, __uuidof(IMMDeviceEnumerator), (void**)&en)))
        return 0;
    IMMDeviceCollection* devs = nullptr;
    if (SUCCEEDED(en->EnumAudioEndpoints(eRender, DEVICE_STATE_ACTIVE, &devs))) {
        UINT nd = 0;
        devs->GetCount(&nd);
        for (UINT d = 0; d < nd; d++) {
            IMMDevice* dev = nullptr;
            if (FAILED(devs->Item(d, &dev))) continue;
            IAudioSessionManager2* mgr = nullptr;
            if (SUCCEEDED(dev->Activate(__uuidof(IAudioSessionManager2), CLSCTX_ALL, nullptr, (void**)&mgr))) {
                IAudioSessionEnumerator* se = nullptr;
                if (SUCCEEDED(mgr->GetSessionEnumerator(&se))) {
                    int ns = 0;
                    se->GetCount(&ns);
                    for (int i = 0; i < ns; i++) {
                        IAudioSessionControl* c = nullptr;
                        if (FAILED(se->GetSession(i, &c))) continue;
                        IAudioSessionControl2* c2 = nullptr;
                        if (SUCCEEDED(c->QueryInterface(__uuidof(IAudioSessionControl2), (void**)&c2))) {
                            DWORD pid = 0;
                            if (SUCCEEDED(c2->GetProcessId(&pid)) && pid == GetCurrentProcessId()) {
                                ISimpleAudioVolume* v = nullptr;
                                if (SUCCEEDED(c->QueryInterface(__uuidof(ISimpleAudioVolume), (void**)&v))) {
                                    if (SUCCEEDED(v->SetMasterVolume(percent / 100.0f, nullptr))) hit++;
                                    v->Release();
                                }
                            }
                            c2->Release();
                        }
                        c->Release();
                    }
                    se->Release();
                }
                mgr->Release();
            }
            dev->Release();
        }
        devs->Release();
    }
    en->Release();
    return hit;
}

/* ------------------------------------------------------------------------------------------- DPI */
void dpi_make_thread_aware() {
    typedef DPI_AWARENESS_CONTEXT(WINAPI * SetCtx)(DPI_AWARENESS_CONTEXT);
    SetCtx f = (SetCtx)GetProcAddress(GetModuleHandleW(L"user32.dll"), "SetThreadDpiAwarenessContext");
    if (f) f(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
}

}  // namespace sysui
