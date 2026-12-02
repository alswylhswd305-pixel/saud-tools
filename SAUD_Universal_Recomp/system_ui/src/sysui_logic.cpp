/*
 * SAUD System UI -- pure logic. No Windows API, no runtime symbols: this file is compiled on its own
 * into tests/test_sysui_logic.cpp's test exe as well as into the game.
 */
#include "sysui.h"

#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <ctype.h>

namespace sysui {

/* ------------------------------------------------------------------------------------------ config */
static bool env_set(EnvGet get, const char* name) {
    const char* v = get(name);
    return v && *v;
}
static bool env_off(const char* v) {
    if (!v) return false;
    char b[8] = {0};
    for (int i = 0; i < 7 && v[i]; i++) b[i] = (char)tolower((unsigned char)v[i]);
    return !strcmp(b, "0") || !strcmp(b, "off") || !strcmp(b, "false") || !strcmp(b, "no");
}

Config decide_config(EnvGet get) {
    Config c;
    if (env_off(get("SAUD_SYSTEM_UI"))) {
        c.why = "switched off (SAUD_SYSTEM_UI=0)";
        return c;
    }
    c.enabled = true;
    /* An automated test drives the game: every dialog keeps its headless answer. */
    static const char* const test_keys[] = {
        "MSGDIALOG_ANSWER", "OSK_AUTO_TEXT", "SF_OSK_TEXT", "PAD_FILE", "PAD_SCRIPT",
        "PAD_AUTOPRESS", "YDKJ_INJECT_PAD", "SAUD_TEST", nullptr};
    std::string hit;
    for (int i = 0; test_keys[i]; i++)
        if (env_set(get, test_keys[i])) { if (!hit.empty()) hit += ","; hit += test_keys[i]; }
    const char* so = get("SAUD_SETTINGS_OFF");
    const bool settings_off = so && *so && strcmp(so, "0") != 0;
    if (settings_off) { if (!hit.empty()) hit += ","; hit += "SAUD_SETTINGS_OFF"; }
    c.test_mode = !hit.empty();
    c.own_msgdialog = !c.test_mode;
    c.own_osk = !c.test_mode;
    c.settings_on = !settings_off;
    c.wrap_pad = !env_set(get, "SF_PADMAP");
    c.why = c.test_mode ? ("test mode (" + hit + "): dialogs stay headless") : "dialogs drawn by the overlay";
    if (!c.settings_on) c.why += ", saved settings not applied";
    if (!c.wrap_pad) c.why += ", SF_PADMAP owns cellPadGetData (menu input not held)";
    return c;
}

/* ------------------------------------------------------------------------------------------ ini */
bool Settings::operator==(const Settings& o) const {
    return display_mode == o.display_mode && window_w == o.window_w && window_h == o.window_h &&
           vsync == o.vsync && fps_cap == o.fps_cap && volume == o.volume && esc_pause == o.esc_pause &&
           trophy_toasts == o.trophy_toasts && render_scale == o.render_scale && prompts == o.prompts;
}

static const char* const prompts_names[PROMPTS_COUNT] = {"auto", "playstation", "xbox", "keyboard"};

std::string settings_serialize(const Settings& s) {
    char b[1024];
    const int pi = (s.prompts >= 0 && s.prompts < PROMPTS_COUNT) ? s.prompts : PROMPTS_AUTO;
    snprintf(b, sizeof b,
             "; SAUD System UI settings (written by the game; safe to edit while it is closed)\n"
             "[display]\n"
             "mode=%s\n"
             "window=%dx%d\n"
             "vsync=%s\n"
             "fps_cap=%d\n"
             "render_scale=%d\n"
             "\n[audio]\n"
             "volume=%d\n"
             "\n[input]\n"
             "esc_pause=%s\n"
             "prompts=%s\n"
             "\n[ui]\n"
             "trophy_toasts=%s\n",
             s.display_mode ? "borderless" : "windowed", s.window_w, s.window_h, s.vsync ? "on" : "off",
             s.fps_cap, s.render_scale, s.volume, s.esc_pause ? "on" : "off", prompts_names[pi],
             s.trophy_toasts ? "on" : "off");
    return b;
}

static std::string trim(const std::string& s) {
    size_t a = 0, b = s.size();
    while (a < b && isspace((unsigned char)s[a])) a++;
    while (b > a && isspace((unsigned char)s[b - 1])) b--;
    return s.substr(a, b - a);
}
static std::string lower(std::string s) {
    for (auto& ch : s) ch = (char)tolower((unsigned char)ch);
    return s;
}
static int parse_onoff(const std::string& v, int* out) {
    if (v == "on" || v == "1" || v == "true" || v == "yes") { *out = 1; return 1; }
    if (v == "off" || v == "0" || v == "false" || v == "no") { *out = 0; return 1; }
    return 0;
}
static int parse_int(const std::string& v, int lo, int hi, int* out) {
    if (v.empty()) return 0;
    char* end = nullptr;
    long n = strtol(v.c_str(), &end, 10);
    if (!end || *end) return 0;
    if (n < lo || n > hi) return 0;
    *out = (int)n;
    return 1;
}

int settings_parse(const std::string& text, Settings* out) {
    Settings s = *out;
    std::string section;
    int understood = 0;
    size_t pos = 0;
    while (pos <= text.size()) {
        size_t nl = text.find('\n', pos);
        if (nl == std::string::npos) nl = text.size();
        std::string line = trim(text.substr(pos, nl - pos));
        pos = nl + 1;
        if (line.empty() || line[0] == ';' || line[0] == '#') continue;
        if (line[0] == '[') {
            size_t e = line.find(']');
            section = lower(trim(line.substr(1, e == std::string::npos ? std::string::npos : e - 1)));
            continue;
        }
        size_t eq = line.find('=');
        if (eq == std::string::npos) continue;
        const std::string k = lower(trim(line.substr(0, eq)));
        const std::string v = lower(trim(line.substr(eq + 1)));
        int n = 0;
        if (section == "display" && k == "mode") {
            if (v == "windowed") { s.display_mode = 0; understood++; }
            else if (v == "borderless" || v == "fullscreen") { s.display_mode = 1; understood++; }
        } else if (section == "display" && k == "window") {
            int w = 0, h = 0;
            size_t x = v.find('x');
            if (x != std::string::npos && parse_int(v.substr(0, x), 320, 16384, &w) &&
                parse_int(v.substr(x + 1), 200, 16384, &h)) {
                s.window_w = w; s.window_h = h; understood++;
            }
        } else if (section == "display" && k == "vsync") {
            if (parse_onoff(v, &n)) { s.vsync = n; understood++; }
        } else if (section == "display" && k == "fps_cap") {
            if (parse_int(v, 0, 1000, &n) && (n == 0 || n == 30 || n == 60)) { s.fps_cap = n; understood++; }
        } else if (section == "display" && k == "render_scale") {
            if (parse_int(v, 1, 4, &n)) { s.render_scale = n; understood++; }
        } else if (section == "input" && k == "prompts") {
            for (int i = 0; i < PROMPTS_COUNT; i++)
                if (v == prompts_names[i]) { s.prompts = i; understood++; break; }
        } else if (section == "audio" && k == "volume") {
            if (parse_int(v, 0, 100, &n)) { s.volume = n; understood++; }
        } else if (section == "input" && k == "esc_pause") {
            if (parse_onoff(v, &n)) { s.esc_pause = n; understood++; }
        } else if (section == "ui" && k == "trophy_toasts") {
            if (parse_onoff(v, &n)) { s.trophy_toasts = n; understood++; }
        }
    }
    *out = s;
    return understood;
}

/* ------------------------------------------------------------------------------------- controllers */
int pad_family_from_sdl_type(int t) {
    switch (t) {
    case 2: case 3: return PAD_XBOX;                 // SDL_GAMEPAD_TYPE_XBOX360, _XBOXONE
    case 4: case 5: case 6: return PAD_PLAYSTATION;  // SDL_GAMEPAD_TYPE_PS3, _PS4, _PS5
    case 0: return PAD_NONE;                         // SDL_GAMEPAD_TYPE_UNKNOWN: not known
    default: return PAD_OTHER;                       // standard, Nintendo, GameCube, Steam
    }
}

int prompt_family(int setting, int last_used, bool any_input_yet, int connected) {
    switch (setting) {
    case PROMPTS_PLAYSTATION: return PAD_PLAYSTATION;
    case PROMPTS_XBOX: return PAD_XBOX;
    case PROMPTS_KEYBOARD: return PAD_NONE;
    default: break;
    }
    const int f = any_input_yet ? last_used : connected;
    return f == PAD_OTHER ? PAD_XBOX : f;   // a generic pad uses the A/B/X/Y positions
}

/* ------------------------------------------------------------------------------------------ OSK text */
bool OskText::insert(char16_t c) {
    if (c < 0x20 || c == 0x7F) return false;
    if (no_space && (c == u' ' || c == 0x3000)) return false;
    if (digits_only && !(c >= u'0' && c <= u'9')) return false;
    if (text.size() >= limit) return false;
    if (caret > text.size()) caret = text.size();
    text.insert(text.begin() + (ptrdiff_t)caret, c);
    caret++;
    return true;
}
size_t OskText::insert_text(const std::u16string& s) {
    size_t n = 0;
    for (char16_t c : s) {
        if (c == u'\r' || c == u'\n' || c == u'\t') c = u' ';
        if (insert(c)) n++;
    }
    return n;
}
bool OskText::backspace() {
    if (caret == 0 || text.empty()) return false;
    if (caret > text.size()) caret = text.size();
    text.erase(text.begin() + (ptrdiff_t)(caret - 1));
    caret--;
    return true;
}
bool OskText::del() {
    if (caret >= text.size()) return false;
    text.erase(text.begin() + (ptrdiff_t)caret);
    return true;
}

/* ------------------------------------------------------------------------------------------ PSF */
static uint16_t le16(const uint8_t* p) { return (uint16_t)(p[0] | (p[1] << 8)); }
static uint32_t le32(const uint8_t* p) { return (uint32_t)(p[0] | (p[1] << 8) | (p[2] << 16) | ((uint32_t)p[3] << 24)); }
static uint32_t be32(const uint8_t* p) { return ((uint32_t)p[0] << 24) | (p[1] << 16) | (p[2] << 8) | p[3]; }
static uint64_t be64(const uint8_t* p) { return ((uint64_t)be32(p) << 32) | be32(p + 4); }

bool psf_parse(const uint8_t* p, size_t n, std::map<std::string, std::string>* strings,
               std::map<std::string, uint32_t>* ints) {
    if (n >= 20 && p[0] == 0 && p[1] == 'P' && p[2] == 'S' && p[3] == 'F') {
        const uint32_t key_table = le32(p + 8), data_table = le32(p + 12), count = le32(p + 16);
        if (key_table > n || data_table > n || count > 4096 || 20 + (size_t)count * 16 > n) return false;
        for (uint32_t i = 0; i < count; i++) {
            const uint8_t* e = p + 20 + i * 16;
            const uint32_t koff = key_table + le16(e), fmt = le16(e + 2), len = le32(e + 4), doff = data_table + le32(e + 12);
            if (koff >= n || doff > n || len > n - doff) continue;
            std::string key;
            for (size_t k = koff; k < n && p[k]; k++) key += (char)p[k];
            if (key.empty()) continue;
            if (fmt == 0x0404 && len >= 4) {
                if (ints) (*ints)[key] = le32(p + doff);
            } else if (fmt == 0x0204 || fmt == 0x0004) {
                std::string v((const char*)p + doff, len);
                size_t z = v.find('\0');
                if (z != std::string::npos) v.resize(z);
                if (strings) (*strings)[key] = v;
            }
        }
        return true;
    }
    /* the text form: KEY=VALUE per line */
    bool any = false;
    std::string t((const char*)p, n);
    size_t pos = 0;
    while (pos < t.size()) {
        size_t nl = t.find('\n', pos);
        if (nl == std::string::npos) nl = t.size();
        std::string line = t.substr(pos, nl - pos);
        pos = nl + 1;
        if (!line.empty() && line.back() == '\r') line.pop_back();
        size_t eq = line.find('=');
        if (eq == std::string::npos || eq == 0) continue;
        std::string k = line.substr(0, eq), v = line.substr(eq + 1);
        bool ident = true;
        for (char ch : k) if (!(isupper((unsigned char)ch) || isdigit((unsigned char)ch) || ch == '_')) ident = false;
        if (!ident) continue;
        if (strings) (*strings)[k] = v;
        any = true;
    }
    return any;
}

/* ------------------------------------------------------------------------------------------ trophies */
bool trp_find(const uint8_t* p, size_t n, const char* name, size_t* off, size_t* size) {
    if (n < 0x40 || be32(p) != 0xDCA24D00u) return false;
    const uint32_t count = be32(p + 0x10), esize = be32(p + 0x14);
    if (esize < 0x40 || count > 1024 || 0x40 + (uint64_t)count * esize > n) return false;
    for (uint32_t i = 0; i < count; i++) {
        const uint8_t* e = p + 0x40 + (size_t)i * esize;
        char nm[33];
        memcpy(nm, e, 32);
        nm[32] = 0;
        if (_stricmp(nm, name) != 0) continue;
        const uint64_t o = be64(e + 32), s = be64(e + 40);
        if (o > n || s > n - o) return false;
        *off = (size_t)o;
        *size = (size_t)s;
        return true;
    }
    return false;
}

static std::string xml_unescape(const std::string& s) {
    std::string o;
    for (size_t i = 0; i < s.size();) {
        if (s[i] == '&') {
            static const struct { const char* e; char c; } ents[] = {
                {"&amp;", '&'}, {"&lt;", '<'}, {"&gt;", '>'}, {"&quot;", '"'}, {"&apos;", '\''}};
            bool done = false;
            for (auto& en : ents) {
                size_t l = strlen(en.e);
                if (s.compare(i, l, en.e) == 0) { o += en.c; i += l; done = true; break; }
            }
            if (!done) { o += s[i]; i++; }
        } else {
            o += s[i++];
        }
    }
    return o;
}
static std::string tag_text(const std::string& body, const char* tag) {
    const std::string open = std::string("<") + tag + ">", close = std::string("</") + tag + ">";
    size_t a = body.find(open);
    if (a == std::string::npos) return "";
    a += open.size();
    size_t b = body.find(close, a);
    if (b == std::string::npos) return "";
    return xml_unescape(trim(body.substr(a, b - a)));
}
static std::string attr(const std::string& head, const char* name) {
    const std::string key = std::string(name) + "=\"";
    size_t a = head.find(key);
    if (a == std::string::npos) return "";
    a += key.size();
    size_t b = head.find('"', a);
    return b == std::string::npos ? "" : head.substr(a, b - a);
}

std::vector<TrophyName> sfm_parse(const std::string& xml) {
    std::vector<TrophyName> out;
    size_t pos = 0;
    for (;;) {
        size_t a = xml.find("<trophy ", pos);
        if (a == std::string::npos) break;
        size_t h = xml.find('>', a);
        if (h == std::string::npos) break;
        size_t e = xml.find("</trophy>", h);
        if (e == std::string::npos) break;
        const std::string head = xml.substr(a, h - a), body = xml.substr(h + 1, e - h - 1);
        TrophyName t;
        const std::string id = attr(head, "id"), ty = attr(head, "ttype");
        t.id = id.empty() ? -1 : atoi(id.c_str());
        t.type = ty.empty() ? '?' : ty[0];
        t.name = tag_text(body, "name");
        t.detail = tag_text(body, "detail");
        if (t.id >= 0) out.push_back(t);
        pos = e + 9;
    }
    return out;
}

std::vector<int> trophy_store_ids(const std::string& json) {
    /* sceNpTrophy.c writes { "trophies": [ { "id": N, "timestamp": T }, ... ] } */
    std::vector<int> ids;
    size_t pos = 0;
    for (;;) {
        size_t a = json.find("\"id\"", pos);
        if (a == std::string::npos) break;
        size_t c = json.find(':', a + 4);
        if (c == std::string::npos) break;
        size_t d = c + 1;
        while (d < json.size() && isspace((unsigned char)json[d])) d++;
        if (d < json.size() && isdigit((unsigned char)json[d])) {
            int v = atoi(json.c_str() + d);
            bool dup = false;
            for (int x : ids) if (x == v) dup = true;
            if (!dup) ids.push_back(v);
        }
        pos = c + 1;
    }
    return ids;
}

/* ------------------------------------------------------------------------------------------ pad */
static inline void wbe16(uint8_t* p, uint16_t v) { p[0] = (uint8_t)(v >> 8); p[1] = (uint8_t)v; }
static inline uint16_t rbe16(const uint8_t* p) { return (uint16_t)((p[0] << 8) | p[1]); }

void pad_neutralize(uint8_t* d) {
    uint8_t* b = d + 4;                       // button[64]
    wbe16(b + 2 * 2, 0);                      // DIGITAL1
    wbe16(b + 3 * 2, 0);                      // DIGITAL2
    for (int i = 4; i <= 7; i++) wbe16(b + i * 2, 0x0080);   // sticks centred
    for (int i = 8; i <= 19; i++) wbe16(b + i * 2, 0);       // pressure
}
uint16_t pad_digital(const uint8_t* d) {
    const uint8_t* b = d + 4;
    return (uint16_t)((rbe16(b + 4) & 0xFF) | ((rbe16(b + 6) & 0xFF) << 8));
}
void pad_or_digital(uint8_t* d, uint16_t mask) {
    uint8_t* b = d + 4;
    wbe16(b + 4, (uint16_t)(rbe16(b + 4) | (mask & 0xFF)));
    wbe16(b + 6, (uint16_t)(rbe16(b + 6) | (mask >> 8)));
}

/* ------------------------------------------------------------------------------------------ UTF-8 */
std::wstring utf8_to_wide(const std::string& s) {
    std::wstring o;
    for (size_t i = 0; i < s.size();) {
        const uint8_t c = (uint8_t)s[i];
        uint32_t cp;
        int extra;
        if (c < 0x80) { cp = c; extra = 0; }
        else if ((c & 0xE0) == 0xC0) { cp = c & 0x1F; extra = 1; }
        else if ((c & 0xF0) == 0xE0) { cp = c & 0x0F; extra = 2; }
        else if ((c & 0xF8) == 0xF0) { cp = c & 0x07; extra = 3; }
        else { o += L'\xFFFD'; i++; continue; }
        if (extra && i + extra >= s.size()) { o += L'\xFFFD'; break; }   // truncated sequence
        bool bad = false;
        for (int k = 1; k <= extra; k++) {
            const uint8_t cc = (uint8_t)s[i + k];
            if ((cc & 0xC0) != 0x80) { bad = true; break; }
            cp = (cp << 6) | (cc & 0x3F);
        }
        if (bad) { o += L'\xFFFD'; i++; continue; }
        i += 1 + extra;
        if (cp >= 0x10000) {
            cp -= 0x10000;
            o += (wchar_t)(0xD800 + (cp >> 10));
            o += (wchar_t)(0xDC00 + (cp & 0x3FF));
        } else {
            o += (wchar_t)cp;
        }
    }
    return o;
}

std::string wide_to_utf8(const std::wstring& w) {
    std::string o;
    for (size_t i = 0; i < w.size(); i++) {
        uint32_t cp = (uint16_t)w[i];
        if (cp >= 0xD800 && cp <= 0xDBFF && i + 1 < w.size() && (uint16_t)w[i + 1] >= 0xDC00 && (uint16_t)w[i + 1] <= 0xDFFF) {
            cp = 0x10000 + ((cp - 0xD800) << 10) + ((uint16_t)w[i + 1] - 0xDC00);
            i++;
        }
        if (cp < 0x80) o += (char)cp;
        else if (cp < 0x800) { o += (char)(0xC0 | (cp >> 6)); o += (char)(0x80 | (cp & 0x3F)); }
        else if (cp < 0x10000) { o += (char)(0xE0 | (cp >> 12)); o += (char)(0x80 | ((cp >> 6) & 0x3F)); o += (char)(0x80 | (cp & 0x3F)); }
        else { o += (char)(0xF0 | (cp >> 18)); o += (char)(0x80 | ((cp >> 12) & 0x3F)); o += (char)(0x80 | ((cp >> 6) & 0x3F)); o += (char)(0x80 | (cp & 0x3F)); }
    }
    return o;
}

}  // namespace sysui
