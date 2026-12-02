/*
 * SAUD System UI -- saud_settings.ini.
 *
 * Where: SAUD_SETTINGS_FILE if set, else next to the game's save folder (the parent of
 * PS3_SAVEDATA_DIR, one per converted game), else next to the exe.
 *
 * What is applied when:
 *   prepare()  : D3D12_VSYNC and FPS_CAP for the n22 backend, which reads them once when it creates the
 *                device. Only when the launcher did not set them itself (then the menu shows that).
 *                Render resolution above 1x: SF_HIDPI=1 + SF_RENDER_SCALE=N, the backend's own native
 *                render-scale path ([sf-hidpi] borderless monitor-size swap chain + [sf-rscale] render
 *                targets at N x the guest size, lowered by the backend until the monitor holds the image).
 *                Only when the launcher set neither SF_HIDPI nor SF_RENDER_SCALE.
 *   UI thread  : volume, window mode and the rest are live.
 * With SAUD_SETTINGS_OFF=1 (automated tests) the file is neither read nor applied.
 */
#include "sysui.h"

#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

namespace sysui {

Settings g_settings;
Settings g_settings_saved;
bool g_env_vsync_locked = false, g_env_fps_locked = false, g_env_hidpi = false;
bool g_settings_file_found = false;
bool g_env_rscale_locked = false;
bool g_hidpi_by_scale = false;
int g_render_scale_boot = 1;

static std::wstring env_w(const wchar_t* name) {
    wchar_t buf[1024];
    DWORD n = GetEnvironmentVariableW(name, buf, 1024);
    return (n && n < 1024) ? std::wstring(buf, n) : std::wstring();
}

static std::wstring parent_dir(std::wstring p) {
    while (!p.empty() && (p.back() == L'\\' || p.back() == L'/')) p.pop_back();
    size_t s = p.find_last_of(L"\\/");
    return s == std::wstring::npos ? std::wstring() : p.substr(0, s);
}

std::wstring settings_path() {
    std::wstring f = env_w(L"SAUD_SETTINGS_FILE");
    if (!f.empty()) return f;
    std::wstring sd = env_w(L"PS3_SAVEDATA_DIR");
    if (!sd.empty()) {
        std::wstring d = parent_dir(sd);
        if (!d.empty()) return d + L"\\saud_settings.ini";
    }
    wchar_t exe[MAX_PATH];
    DWORD n = GetModuleFileNameW(nullptr, exe, MAX_PATH);
    std::wstring d = (n && n < MAX_PATH) ? parent_dir(std::wstring(exe, n)) : L".";
    return d + L"\\saud_settings.ini";
}

static bool read_file(const std::wstring& path, std::string* out) {
    HANDLE h = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr, OPEN_EXISTING, 0, nullptr);
    if (h == INVALID_HANDLE_VALUE) return false;
    LARGE_INTEGER sz{};
    bool ok = GetFileSizeEx(h, &sz) && sz.QuadPart < (1 << 20);
    if (ok) {
        out->resize((size_t)sz.QuadPart);
        DWORD got = 0;
        ok = out->empty() || (ReadFile(h, &(*out)[0], (DWORD)out->size(), &got, nullptr) && got == out->size());
    }
    CloseHandle(h);
    return ok;
}

void settings_load_and_apply_env() {
    g_env_hidpi = getenv("SF_HIDPI") && *getenv("SF_HIDPI") && strcmp(getenv("SF_HIDPI"), "0") != 0;
    const char* vs = getenv("D3D12_VSYNC");
    const char* fc = getenv("FPS_CAP");
    const char* rse = getenv("SF_RENDER_SCALE");
    g_env_vsync_locked = vs && *vs;
    g_env_fps_locked = fc && *fc;
    g_env_rscale_locked = (rse && *rse) || g_env_hidpi;   // the launcher owns the presentation path

    Settings s;
    if (g_cfg.settings_on) {
        const std::wstring path = settings_path();
        std::string text;
        if (read_file(path, &text)) {
            int n = settings_parse(text, &s);
            g_settings_file_found = n > 0;
            log("settings: %s (%d keys)", wide_to_utf8(path).c_str(), n);
        } else {
            log("settings: %s (not there yet, defaults)", wide_to_utf8(path).c_str());
        }
    } else {
        log("settings: SAUD_SETTINGS_OFF set, saved settings not applied");
    }

    /* what the backend will actually use */
    if (g_env_vsync_locked) s.vsync = strcmp(vs, "0") != 0;
    else if (g_cfg.settings_on && !s.vsync) _putenv_s("D3D12_VSYNC", "0");
    if (g_env_fps_locked) {
        int v = atoi(fc);
        s.fps_cap = v;
    } else if (g_cfg.settings_on && s.fps_cap != 60) {
        char b[16];
        snprintf(b, sizeof b, "%d", s.fps_cap);
        _putenv_s("FPS_CAP", b);
    }
    if (g_env_rscale_locked) {
        int v = rse && *rse ? atoi(rse) : 1;
        s.render_scale = v < 1 ? 1 : (v > 4 ? 4 : v);
    } else if (g_cfg.settings_on && s.render_scale > 1) {
        char b[16];
        snprintf(b, sizeof b, "%d", s.render_scale);
        _putenv_s("SF_HIDPI", "1");
        _putenv_s("SF_RENDER_SCALE", b);
        g_hidpi_by_scale = true;
        g_env_hidpi = true;            // the backend owns the window layout from now on (like a launcher SF_HIDPI)
    }
    g_render_scale_boot = (g_env_rscale_locked || g_hidpi_by_scale) ? s.render_scale : 1;
    g_settings = s;
    g_settings_saved = s;
    g_esc_pause_on.store(s.esc_pause);
    static const char* const pn[PROMPTS_COUNT] = {"auto", "playstation", "xbox", "keyboard"};
    log("settings: vsync=%s%s fps_cap=%d%s volume=%d mode=%s esc_pause=%d render_scale=%d%s prompts=%s",
        s.vsync ? "on" : "off", g_env_vsync_locked ? " (launcher)" : "", s.fps_cap, g_env_fps_locked ? " (launcher)" : "",
        s.volume, s.display_mode ? "borderless" : "windowed", s.esc_pause, s.render_scale,
        g_env_rscale_locked ? " (launcher)" : (g_hidpi_by_scale ? " (SF_HIDPI=1 + SF_RENDER_SCALE set)" : ""),
        pn[(s.prompts >= 0 && s.prompts < PROMPTS_COUNT) ? s.prompts : 0]);
}

bool settings_save(std::wstring* err) {
    if (!g_cfg.settings_on) {
        if (err) *err = L"Settings are not saved while SAUD_SETTINGS_OFF is set.";
        return false;
    }
    const std::wstring path = settings_path();
    const std::string text = settings_serialize(g_settings);
    const std::wstring tmp = path + L".writing";
    HANDLE h = CreateFileW(tmp.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (h == INVALID_HANDLE_VALUE) {
        if (err) *err = L"Could not write " + path;
        log("settings: cannot write %s (error %lu)", wide_to_utf8(tmp).c_str(), GetLastError());
        return false;
    }
    DWORD put = 0;
    BOOL ok = WriteFile(h, text.data(), (DWORD)text.size(), &put, nullptr) && put == text.size();
    FlushFileBuffers(h);
    CloseHandle(h);
    /* the settings file is this module's own file: replacing it is how it is updated */
    if (ok) ok = MoveFileExW(tmp.c_str(), path.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH);
    if (!ok) {
        if (err) *err = L"Could not write " + path;
        log("settings: cannot replace %s (error %lu)", wide_to_utf8(path).c_str(), GetLastError());
        return false;
    }
    g_settings_saved = g_settings;
    log("settings: saved %s", wide_to_utf8(path).c_str());
    return true;
}

}  // namespace sysui
