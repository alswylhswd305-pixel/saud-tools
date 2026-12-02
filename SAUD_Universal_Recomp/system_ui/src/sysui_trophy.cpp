/*
 * SAUD System UI -- trophy notifications.
 *
 * The runtime's sceNpTrophy writes every unlock to <PS3_GAMEDATA_ROOT>/trophies/<commId>.json. This
 * watcher (UI thread, once a second) notices new ids in those files and turns them into toasts. The
 * trophy's name comes from the game's own TROPDIR/<commId>/TROPHY.TRP (TROP_01.SFM English, else
 * TROP.SFM). What was unlocked before the game started is not announced again.
 */
#include "sysui.h"

#include <windows.h>
#include <set>

namespace sysui {

static std::wstring s_store;                       // trophies folder
static std::map<std::wstring, std::set<int>> s_seen;   // per json file
static std::map<std::wstring, std::map<int, TrophyName>> s_names;   // per commId
static std::map<std::wstring, FILETIME> s_mtime;

static std::wstring env_w(const wchar_t* name) {
    wchar_t buf[1024];
    DWORD n = GetEnvironmentVariableW(name, buf, 1024);
    return (n && n < 1024) ? std::wstring(buf, n) : std::wstring();
}
static bool read_all(const std::wstring& path, std::string* out, size_t max) {
    HANDLE h = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, 0, nullptr);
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

static std::map<int, TrophyName> load_names(const std::wstring& comm) {
    std::map<int, TrophyName> names;
    std::wstring vfs = env_w(L"PS3_VFS_ROOT");
    std::vector<std::wstring> dirs, cands;
    if (!vfs.empty()) {
        dirs.push_back(vfs + L"\\PS3_GAME\\TROPDIR");
        dirs.push_back(vfs + L"\\TROPDIR");
    }
    dirs.push_back(L"PS3_GAME\\TROPDIR");
    /* the store is named by the communication id (NPWR01630), the disc folder adds the
     * service suffix (NPWR01630_00): take the exact name first, then any <id>_NN */
    for (auto& d : dirs) {
        cands.push_back(d + L"\\" + comm + L"\\TROPHY.TRP");
        WIN32_FIND_DATAW fd;
        HANDLE f = FindFirstFileW((d + L"\\" + comm + L"_*").c_str(), &fd);
        if (f == INVALID_HANDLE_VALUE) continue;
        do {
            if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) cands.push_back(d + L"\\" + fd.cFileName + L"\\TROPHY.TRP");
        } while (FindNextFileW(f, &fd));
        FindClose(f);
    }
    for (auto& p : cands) {
        std::string trp;
        if (!read_all(p, &trp, 64u << 20)) continue;
        const uint8_t* d = (const uint8_t*)trp.data();
        size_t off = 0, sz = 0;
        if (!trp_find(d, trp.size(), "TROP_01.SFM", &off, &sz) && !trp_find(d, trp.size(), "TROP.SFM", &off, &sz)) continue;
        for (auto& t : sfm_parse(std::string((const char*)d + off, sz))) names[t.id] = t;
        log("trophies: %u names from %s", (unsigned)names.size(), wide_to_utf8(p).c_str());
        break;
    }
    return names;
}

static void scan(std::vector<Toast>* out) {
    WIN32_FIND_DATAW fd;
    HANDLE f = FindFirstFileW((s_store + L"\\*.json").c_str(), &fd);
    if (f == INVALID_HANDLE_VALUE) return;
    do {
        const std::wstring file = fd.cFileName;
        auto mt = s_mtime.find(file);
        if (mt != s_mtime.end() && CompareFileTime(&mt->second, &fd.ftLastWriteTime) == 0) continue;
        s_mtime[file] = fd.ftLastWriteTime;
        std::string json;
        if (!read_all(s_store + L"\\" + file, &json, 1 << 20)) continue;
        const std::wstring comm = file.substr(0, file.size() - 5);
        const bool first = s_seen.find(file) == s_seen.end();
        std::set<int>& seen = s_seen[file];
        for (int id : trophy_store_ids(json)) {
            if (seen.count(id)) continue;
            seen.insert(id);
            if (first && !out) continue;
            if (!out) continue;
            if (s_names.find(comm) == s_names.end()) s_names[comm] = load_names(comm);
            Toast t;
            auto nm = s_names[comm].find(id);
            if (nm != s_names[comm].end() && !nm->second.name.empty()) {
                t.line = utf8_to_wide(nm->second.name);
                t.type = nm->second.type;
            } else {
                t.line = L"Trophy #" + std::to_wstring(id);
            }
            const wchar_t* kind = t.type == 'P' ? L"Platinum" : t.type == 'G' ? L"Gold" : t.type == 'S' ? L"Silver" : t.type == 'B' ? L"Bronze" : L"";
            t.title = *kind ? std::wstring(L"Trophy unlocked · ") + kind : L"Trophy unlocked";
            out->push_back(t);
            log("trophy toast: id %d (%s)", id, wide_to_utf8(t.line).c_str());
        }
    } while (FindNextFileW(f, &fd));
    FindClose(f);
}

void trophy_init() {
    std::wstring root = env_w(L"PS3_GAMEDATA_ROOT");
    s_store = root.empty() ? std::wstring(L"gamedata\\trophies") : root + L"\\trophies";
    scan(nullptr);   // what is already unlocked is the baseline
    log("trophies: watching %s", wide_to_utf8(s_store).c_str());
}

void trophy_poll(std::vector<Toast>* out) { scan(out); }

}  // namespace sysui
