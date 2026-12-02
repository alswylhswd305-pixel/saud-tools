/*
 * SAUD System UI -- the Saves view's data: the save folders in PS3_SAVEDATA_DIR (the runtime's clean
 * PC layout) or the PS3 layout under PS3_GAMEDATA_ROOT, their PARAM.SFO text, size, date and icon.
 *
 * Read-only for the game's data. "Back up" copies a save folder into saves_backup\ next to the save
 * folder, into a new time-stamped folder, never overwriting anything; it refuses while the game is
 * writing a save (ps3_savedata_busy).
 */
#include "sysui.h"

#include <windows.h>
#include <wincodec.h>
#include <algorithm>
#include <map>

extern "C" int ps3_savedata_busy(void);   // libs/system/cellSaveData.c

namespace sysui {

static std::wstring env_w(const wchar_t* name) {
    wchar_t buf[1024];
    DWORD n = GetEnvironmentVariableW(name, buf, 1024);
    return (n && n < 1024) ? std::wstring(buf, n) : std::wstring();
}
static std::wstring full_path(const std::wstring& p) {
    wchar_t buf[MAX_PATH * 2];
    DWORD n = GetFullPathNameW(p.c_str(), MAX_PATH * 2, buf, nullptr);
    std::wstring r = (n && n < MAX_PATH * 2) ? std::wstring(buf, n) : p;
    for (auto& ch : r) if (ch == L'/') ch = L'\\';
    while (r.size() > 3 && r.back() == L'\\') r.pop_back();
    return r;
}

std::wstring saves_root(std::wstring* note) {
    std::wstring sd = env_w(L"PS3_SAVEDATA_DIR");
    if (!sd.empty()) { if (note) *note = L"PS3_SAVEDATA_DIR"; return full_path(sd); }
    std::wstring gd = env_w(L"PS3_GAMEDATA_ROOT");
    if (!gd.empty()) { if (note) *note = L"PS3 layout"; return full_path(gd + L"\\dev_hdd0\\home\\00000001\\savedata"); }
    if (note) *note = L"default";
    return full_path(L"gamedata\\dev_hdd0\\home\\00000001\\savedata");
}

static bool read_small(const std::wstring& path, std::string* out, size_t max) {
    HANDLE h = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr, OPEN_EXISTING, 0, nullptr);
    if (h == INVALID_HANDLE_VALUE) return false;
    LARGE_INTEGER sz{};
    bool ok = GetFileSizeEx(h, &sz) && (uint64_t)sz.QuadPart <= max;
    if (ok) {
        out->resize((size_t)sz.QuadPart);
        DWORD got = 0;
        ok = out->empty() || (ReadFile(h, &(*out)[0], (DWORD)out->size(), &got, nullptr) && got == out->size());
    }
    CloseHandle(h);
    return ok;
}

std::vector<SaveEntry> saves_scan(const std::wstring& root) {
    std::vector<SaveEntry> out;
    WIN32_FIND_DATAW fd;
    HANDLE f = FindFirstFileW((root + L"\\*").c_str(), &fd);
    if (f == INVALID_HANDLE_VALUE) return out;
    do {
        if (!(fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) || fd.cFileName[0] == L'.') continue;
        SaveEntry e;
        e.dir = fd.cFileName;
        e.path = root + L"\\" + e.dir;
        WIN32_FIND_DATAW gd;
        HANDLE g = FindFirstFileW((e.path + L"\\*").c_str(), &gd);
        bool has_sfo = false;
        if (g != INVALID_HANDLE_VALUE) {
            do {
                if (gd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
                e.bytes += ((uint64_t)gd.nFileSizeHigh << 32) | gd.nFileSizeLow;
                const uint64_t t = ((uint64_t)gd.ftLastWriteTime.dwHighDateTime << 32) | gd.ftLastWriteTime.dwLowDateTime;
                if (t > e.mtime) e.mtime = t;
                if (!_wcsicmp(gd.cFileName, L"PARAM.SFO")) has_sfo = true;
                if (!_wcsicmp(gd.cFileName, L"ICON0.PNG")) e.icon = e.path + L"\\" + gd.cFileName;
            } while (FindNextFileW(g, &gd));
            FindClose(g);
        }
        if (!has_sfo) continue;   // not a save folder
        std::string sfo;
        if (read_small(e.path + L"\\PARAM.SFO", &sfo, 1 << 20)) {
            std::map<std::string, std::string> s;
            psf_parse((const uint8_t*)sfo.data(), sfo.size(), &s, nullptr);
            e.title = utf8_to_wide(s["TITLE"]);
            e.subtitle = utf8_to_wide(s["SUB_TITLE"]);
            e.detail = utf8_to_wide(s["DETAIL"]);
        }
        out.push_back(e);
    } while (FindNextFileW(f, &fd));
    FindClose(f);
    std::sort(out.begin(), out.end(), [](const SaveEntry& a, const SaveEntry& b) { return a.mtime > b.mtime; });
    return out;
}

static bool copy_tree(const std::wstring& src, const std::wstring& dst, std::wstring* err) {
    if (!CreateDirectoryW(dst.c_str(), nullptr)) {
        if (err) *err = L"Could not create " + dst;
        return false;
    }
    WIN32_FIND_DATAW fd;
    HANDLE f = FindFirstFileW((src + L"\\*").c_str(), &fd);
    if (f == INVALID_HANDLE_VALUE) return true;
    bool ok = true;
    do {
        if (!wcscmp(fd.cFileName, L".") || !wcscmp(fd.cFileName, L"..")) continue;
        const std::wstring s = src + L"\\" + fd.cFileName, d = dst + L"\\" + fd.cFileName;
        if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) ok = copy_tree(s, d, err);
        else if (!CopyFileW(s.c_str(), d.c_str(), TRUE)) {   // never overwrites
            if (err) *err = L"Could not copy " + std::wstring(fd.cFileName);
            ok = false;
        }
    } while (ok && FindNextFileW(f, &fd));
    FindClose(f);
    return ok;
}

bool saves_backup(const SaveEntry& e, std::wstring* dest, std::wstring* err) {
    if (ps3_savedata_busy()) {
        if (err) *err = L"The game is saving right now. Try again in a moment.";
        return false;
    }
    std::wstring parent = e.path.substr(0, e.path.find_last_of(L'\\'));
    std::wstring up = parent.substr(0, parent.find_last_of(L'\\'));
    const std::wstring base = up + L"\\saves_backup";
    CreateDirectoryW(base.c_str(), nullptr);   // fine if it is already there
    SYSTEMTIME t;
    GetLocalTime(&t);
    wchar_t stamp[32];
    swprintf(stamp, 32, L"%04u%02u%02u-%02u%02u%02u", t.wYear, t.wMonth, t.wDay, t.wHour, t.wMinute, t.wSecond);
    std::wstring d = base + L"\\" + e.dir + L"_" + stamp;
    for (int i = 2; GetFileAttributesW(d.c_str()) != INVALID_FILE_ATTRIBUTES && i < 100; i++)
        d = base + L"\\" + e.dir + L"_" + stamp + L"_" + std::to_wstring(i);
    if (!copy_tree(e.path, d, err)) {
        log("saves: backup of %s stopped: %s", wide_to_utf8(e.dir).c_str(), err ? wide_to_utf8(*err).c_str() : "");
        return false;
    }
    if (dest) *dest = d;
    log("saves: backed up %s to %s", wide_to_utf8(e.dir).c_str(), wide_to_utf8(d).c_str());
    return true;
}

/* ICON0.PNG -> 32bpp premultiplied DIB of w x h, cached for the life of the process */
void* saves_icon(const std::wstring& png, int w, int h) {
    static std::map<std::wstring, HBITMAP> cache;
    static IWICImagingFactory* wic = nullptr;
    if (png.empty() || w <= 0 || h <= 0) return nullptr;
    const std::wstring key = png + L"|" + std::to_wstring(w) + L"x" + std::to_wstring(h);
    auto it = cache.find(key);
    if (it != cache.end()) return it->second;
    HBITMAP bmp = nullptr;
    if (!wic && FAILED(CoCreateInstance(CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&wic))))
        wic = nullptr;
    if (wic) {
        IWICBitmapDecoder* dec = nullptr;
        IWICBitmapFrameDecode* fr = nullptr;
        IWICBitmapScaler* sc = nullptr;
        IWICFormatConverter* cv = nullptr;
        if (SUCCEEDED(wic->CreateDecoderFromFilename(png.c_str(), nullptr, GENERIC_READ, WICDecodeMetadataCacheOnDemand, &dec)) &&
            SUCCEEDED(dec->GetFrame(0, &fr)) && SUCCEEDED(wic->CreateBitmapScaler(&sc)) &&
            SUCCEEDED(sc->Initialize(fr, (UINT)w, (UINT)h, WICBitmapInterpolationModeFant)) &&
            SUCCEEDED(wic->CreateFormatConverter(&cv)) &&
            SUCCEEDED(cv->Initialize(sc, GUID_WICPixelFormat32bppPBGRA, WICBitmapDitherTypeNone, nullptr, 0, WICBitmapPaletteTypeCustom))) {
            BITMAPINFO bi{};
            bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
            bi.bmiHeader.biWidth = w;
            bi.bmiHeader.biHeight = -h;
            bi.bmiHeader.biPlanes = 1;
            bi.bmiHeader.biBitCount = 32;
            void* bits = nullptr;
            bmp = CreateDIBSection(nullptr, &bi, DIB_RGB_COLORS, &bits, nullptr, 0);
            if (bmp && FAILED(cv->CopyPixels(nullptr, (UINT)w * 4, (UINT)(w * h * 4), (BYTE*)bits))) {
                DeleteObject(bmp);
                bmp = nullptr;
            }
        }
        if (cv) cv->Release();
        if (sc) sc->Release();
        if (fr) fr->Release();
        if (dec) dec->Release();
    }
    cache[key] = bmp;
    return bmp;
}

}  // namespace sysui
