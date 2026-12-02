/*
 * Unit tests of system_ui/src/sysui_logic.cpp (pure logic, no window, no game).
 * Built and run by SAUD_Universal_Recomp/tests/test_system_ui.py:
 *   clang-cl /std:c++17 /EHsc /utf-8 /I..\src test_sysui_logic.cpp ..\src\sysui_logic.cpp
 * Prints one line per failed check and "ALL n CHECKS PASSED" at the end; exit code = failures.
 */
#include "sysui.h"

#include <stdio.h>
#include <string.h>
#include <map>
#include <string>
#include <vector>

using namespace sysui;

static int g_checks = 0, g_fail = 0;
#define CHECK(c)                                                                 \
    do {                                                                         \
        g_checks++;                                                              \
        if (!(c)) { g_fail++; printf("FAIL %s:%d  %s\n", __FILE__, __LINE__, #c); } \
    } while (0)

/* --------------------------------------------------------------------------------- config */
static std::map<std::string, std::string> g_env;
static const char* fake_env(const char* n) {
    auto it = g_env.find(n);
    return it == g_env.end() ? nullptr : it->second.c_str();
}
static Config cfg(std::map<std::string, std::string> env) {
    g_env = env;
    return decide_config(fake_env);
}

static void test_config() {
    Config c = cfg({});
    CHECK(c.enabled && !c.test_mode && c.own_msgdialog && c.own_osk && c.settings_on && c.wrap_pad);

    for (const char* off : {"0", "off", "OFF", "false", "no"}) {
        c = cfg({{"SAUD_SYSTEM_UI", off}});
        CHECK(!c.enabled && !c.own_msgdialog && !c.own_osk && !c.wrap_pad);
    }
    c = cfg({{"SAUD_SYSTEM_UI", "1"}});
    CHECK(c.enabled && c.own_msgdialog);

    /* every automated-test key keeps the dialogs headless */
    for (const char* k : {"MSGDIALOG_ANSWER", "OSK_AUTO_TEXT", "SF_OSK_TEXT", "PAD_FILE", "PAD_SCRIPT", "PAD_AUTOPRESS",
                          "YDKJ_INJECT_PAD", "SAUD_TEST"}) {
        c = cfg({{k, "yes"}});
        CHECK(c.enabled && c.test_mode && !c.own_msgdialog && !c.own_osk);
        CHECK(c.settings_on);
    }
    c = cfg({{"MSGDIALOG_ANSWER", ""}});   // empty = unset
    CHECK(!c.test_mode && c.own_msgdialog);

    c = cfg({{"SAUD_SETTINGS_OFF", "1"}});
    CHECK(c.test_mode && !c.settings_on && !c.own_msgdialog);
    c = cfg({{"SAUD_SETTINGS_OFF", "0"}});
    CHECK(!c.test_mode && c.settings_on && c.own_msgdialog);

    /* the engine's run_test / play_test environment */
    c = cfg({{"MSGDIALOG_ANSWER", "yes"}, {"SAUD_SETTINGS_OFF", "1"}});
    CHECK(c.enabled && c.test_mode && !c.own_msgdialog && !c.own_osk && !c.settings_on);

    c = cfg({{"SF_PADMAP", "1"}});
    CHECK(c.enabled && !c.wrap_pad && c.own_msgdialog);
}

/* ------------------------------------------------------------------------------- settings */
static void test_settings() {
    Settings a;
    a.display_mode = 1; a.window_w = 1920; a.window_h = 1080; a.vsync = 0; a.fps_cap = 30;
    a.volume = 35; a.esc_pause = 0; a.trophy_toasts = 0; a.render_scale = 3; a.prompts = PROMPTS_PLAYSTATION;
    Settings b;
    CHECK(settings_parse(settings_serialize(a), &b) == 9);   // 9 keys (window holds both sizes)
    CHECK(a == b);

    Settings d;
    CHECK(settings_parse(settings_serialize(d), &b) == 9 && b == d);
    CHECK(d.render_scale == 1 && d.prompts == PROMPTS_AUTO);   // defaults: original resolution, automatic prompts

    /* every prompt style survives a round trip; an out-of-range value is written as auto */
    for (int i = 0; i < PROMPTS_COUNT; i++) {
        Settings e; e.prompts = i; Settings f;
        CHECK(settings_parse(settings_serialize(e), &f) == 9 && f.prompts == i);
    }
    { Settings e; e.prompts = 42; Settings f; f.prompts = PROMPTS_XBOX;
      CHECK(settings_parse(settings_serialize(e), &f) == 9 && f.prompts == PROMPTS_AUTO); }

    /* bad values leave the old value; unknown keys and sections are ignored */
    Settings c;
    int n = settings_parse("[display]\nfps_cap=45\nvsync=maybe\nwindow=10x10\nmode=tv\n[audio]\nvolume=101\n"
                           "[other]\nvolume=5\n[ui]\nunknown=1\n[display]\nrender_scale=0\nrender_scale=5\nrender_scale=2.5\n"
                           "[input]\nprompts=nintendo\n[display]\nprompts=xbox\n", &c);
    CHECK(n == 0);
    CHECK(c == Settings());

    /* comments, spaces, CRLF, case */
    n = settings_parse("; comment\r\n# other\r\n [Display] \r\n Mode = Borderless \r\nFPS_CAP=0\r\n[AUDIO]\r\nvolume = 0\r\n", &c);
    CHECK(n == 3 && c.display_mode == 1 && c.fps_cap == 0 && c.volume == 0);
    CHECK(settings_parse("", &c) == 0);
    n = settings_parse("[Display]\nRender_Scale = 4\n[Input]\nPrompts = PlayStation\n", &c);
    CHECK(n == 2 && c.render_scale == 4 && c.prompts == PROMPTS_PLAYSTATION);
}

/* ------------------------------------------------------------------------- button prompts */
static void test_prompts() {
    /* SDL_GamepadType (SDL3 3.4) -> family */
    CHECK(pad_family_from_sdl_type(0) == PAD_NONE);          // unknown
    CHECK(pad_family_from_sdl_type(1) == PAD_OTHER);         // standard
    CHECK(pad_family_from_sdl_type(2) == PAD_XBOX);          // Xbox 360
    CHECK(pad_family_from_sdl_type(3) == PAD_XBOX);          // Xbox One / Series
    CHECK(pad_family_from_sdl_type(4) == PAD_PLAYSTATION);   // DualShock 3
    CHECK(pad_family_from_sdl_type(5) == PAD_PLAYSTATION);   // DualShock 4
    CHECK(pad_family_from_sdl_type(6) == PAD_PLAYSTATION);   // DualSense
    CHECK(pad_family_from_sdl_type(7) == PAD_OTHER);         // Switch Pro
    CHECK(pad_family_from_sdl_type(12) == PAD_OTHER);        // Steam

    /* forced styles ignore the devices */
    CHECK(prompt_family(PROMPTS_PLAYSTATION, PAD_XBOX, true, PAD_XBOX) == PAD_PLAYSTATION);
    CHECK(prompt_family(PROMPTS_XBOX, PAD_PLAYSTATION, true, PAD_PLAYSTATION) == PAD_XBOX);
    CHECK(prompt_family(PROMPTS_KEYBOARD, PAD_PLAYSTATION, true, PAD_PLAYSTATION) == PAD_NONE);
    /* Automatic: nothing used yet -> the connected controller (none = keyboard) */
    CHECK(prompt_family(PROMPTS_AUTO, PAD_NONE, false, PAD_PLAYSTATION) == PAD_PLAYSTATION);
    CHECK(prompt_family(PROMPTS_AUTO, PAD_NONE, false, PAD_XBOX) == PAD_XBOX);
    CHECK(prompt_family(PROMPTS_AUTO, PAD_NONE, false, PAD_NONE) == PAD_NONE);
    CHECK(prompt_family(PROMPTS_AUTO, PAD_NONE, false, PAD_OTHER) == PAD_XBOX);
    /* Automatic: then the device used last, even with another one connected */
    CHECK(prompt_family(PROMPTS_AUTO, PAD_NONE, true, PAD_PLAYSTATION) == PAD_NONE);       // keyboard used
    CHECK(prompt_family(PROMPTS_AUTO, PAD_PLAYSTATION, true, PAD_XBOX) == PAD_PLAYSTATION);
    CHECK(prompt_family(PROMPTS_AUTO, PAD_XBOX, true, PAD_PLAYSTATION) == PAD_XBOX);
    CHECK(prompt_family(-1, PAD_XBOX, true, PAD_NONE) == PAD_XBOX);                       // unknown = automatic
}

/* ------------------------------------------------------------------------------------ OSK */
static void test_osk() {
    OskText t;
    t.limit = 5;
    CHECK(t.insert(u'a') && t.insert(u'b') && t.insert(u'c'));
    CHECK(t.text == u"abc" && t.caret == 3);
    t.left(); t.left();
    CHECK(t.insert(u'X') && t.text == u"aXbc" && t.caret == 2);
    CHECK(t.insert(u'Y') && t.text == u"aXYbc");
    CHECK(!t.insert(u'Z'));   // limit
    CHECK(t.backspace() && t.text == u"aXbc" && t.caret == 2);
    CHECK(t.del() && t.text == u"aXc");
    t.end();
    CHECK(!t.del());
    t.home();
    CHECK(!t.backspace());
    CHECK(!t.insert(u'\n') && !t.insert(0x7F));

    OskText n;
    n.no_space = true;
    CHECK(!n.insert(u' ') && !n.insert(0x3000) && n.insert(u'a'));

    OskText dg;
    dg.digits_only = true;
    CHECK(dg.insert(u'7') && !dg.insert(u'a') && !dg.insert(u'-'));

    OskText p;
    p.limit = 8;
    CHECK(p.insert_text(u"ab\ncd\tefghij") == 8);
    CHECK(p.text == u"ab cd ef");

    OskText jp;
    CHECK(jp.insert_text(u"さうど") == 3 && jp.text.size() == 3);
}

/* ------------------------------------------------------------------------------------ PSF */
static void put16(std::vector<uint8_t>& v, size_t o, uint16_t x) { v[o] = (uint8_t)x; v[o + 1] = (uint8_t)(x >> 8); }
static void put32(std::vector<uint8_t>& v, size_t o, uint32_t x) { for (int i = 0; i < 4; i++) v[o + i] = (uint8_t)(x >> (8 * i)); }

static std::vector<uint8_t> make_psf() {
    struct E { const char* k; uint16_t fmt; std::string data; uint32_t max; };
    std::vector<E> es = {{"DETAIL", 0x0204, "Chapter 3\nHard", 1024},
                         {"PARAMS", 0x0004, std::string("\x01\x02", 2), 64},
                         {"SAVEDATA_LIST_PARAM", 0x0404, std::string("\x2A\0\0\0", 4), 4},
                         {"SUB_TITLE", 0x0204, std::string("\xE5\x8D\x9A"), 128},
                         {"TITLE", 0x0204, "Samurai Save", 128}};
    std::string keys;
    std::vector<uint32_t> koff;
    for (auto& e : es) { koff.push_back((uint32_t)keys.size()); keys += e.k; keys += '\0'; }
    while (keys.size() % 4) keys += '\0';
    const uint32_t key_table = 20 + 16 * (uint32_t)es.size(), data_table = key_table + (uint32_t)keys.size();
    uint32_t dsz = 0;
    for (auto& e : es) dsz += e.max;
    std::vector<uint8_t> v(data_table + dsz, 0);
    v[0] = 0; v[1] = 'P'; v[2] = 'S'; v[3] = 'F';
    put32(v, 4, 0x101);
    put32(v, 8, key_table);
    put32(v, 12, data_table);
    put32(v, 16, (uint32_t)es.size());
    memcpy(&v[key_table], keys.data(), keys.size());
    uint32_t doff = 0;
    for (size_t i = 0; i < es.size(); i++) {
        const size_t e = 20 + 16 * i;
        put16(v, e, (uint16_t)koff[i]);
        put16(v, e + 2, es[i].fmt);
        uint32_t len = (uint32_t)es[i].data.size() + (es[i].fmt == 0x0204 ? 1 : 0);
        put32(v, e + 4, len);
        put32(v, e + 8, es[i].max);
        put32(v, e + 12, doff);
        memcpy(&v[data_table + doff], es[i].data.data(), es[i].data.size());
        doff += es[i].max;
    }
    return v;
}

static void test_psf() {
    const auto v = make_psf();
    std::map<std::string, std::string> s;
    std::map<std::string, uint32_t> n;
    CHECK(psf_parse(v.data(), v.size(), &s, &n));
    CHECK(s["TITLE"] == "Samurai Save");
    CHECK(s["DETAIL"] == "Chapter 3\nHard");
    CHECK(utf8_to_wide(s["SUB_TITLE"]) == L"博");
    CHECK(n["SAVEDATA_LIST_PARAM"] == 42);

    /* truncated binary: rejected, no crash */
    CHECK(!psf_parse(v.data(), 30, &s, &n));
    /* text form */
    const std::string t = "TITLE=Old Save\r\nSUB_TITLE=Slot 1\nnot a key=1\n";
    s.clear();
    CHECK(psf_parse((const uint8_t*)t.data(), t.size(), &s, nullptr));
    CHECK(s["TITLE"] == "Old Save" && s["SUB_TITLE"] == "Slot 1" && s.count("not a key") == 0);
    const std::string junk = "\x01\x02\x03";
    CHECK(!psf_parse((const uint8_t*)junk.data(), junk.size(), &s, nullptr));
}

/* ------------------------------------------------------------------------------- trophies */
static void put_be32(std::vector<uint8_t>& v, size_t o, uint32_t x) { for (int i = 0; i < 4; i++) v[o + i] = (uint8_t)(x >> (24 - 8 * i)); }
static void put_be64(std::vector<uint8_t>& v, size_t o, uint64_t x) { put_be32(v, o, (uint32_t)(x >> 32)); put_be32(v, o + 4, (uint32_t)x); }

static void test_trophies() {
    const std::string sfm =
        "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<trophyconf version=\"1.1\">\n"
        "<trophy id=\"000\" hidden=\"no\" ttype=\"P\" pid=\"000\"><name>All Done</name><detail>Every trophy</detail></trophy>\n"
        "<trophy id=\"001\" hidden=\"no\" ttype=\"B\" pid=\"000\"><name>First &amp; Best</name><detail>Win</detail></trophy>\n"
        "<trophy id=\"012\" hidden=\"yes\" ttype=\"G\" pid=\"000\"><name>\xE7\x84\xA1\xE5\x8F\x8C</name><detail>x</detail></trophy>\n"
        "</trophyconf>\n";
    std::vector<uint8_t> trp(0x40 + 2 * 0x40, 0);
    const size_t data_off = trp.size();
    trp.insert(trp.end(), sfm.begin(), sfm.end());
    put_be32(trp, 0, 0xDCA24D00u);
    put_be32(trp, 4, 1);
    put_be64(trp, 8, trp.size());
    put_be32(trp, 0x10, 2);
    put_be32(trp, 0x14, 0x40);
    memcpy(&trp[0x40], "ICON0.PNG", 9);
    put_be64(trp, 0x40 + 32, data_off);
    put_be64(trp, 0x40 + 40, 0);
    memcpy(&trp[0x80], "TROP.SFM", 8);
    put_be64(trp, 0x80 + 32, data_off);
    put_be64(trp, 0x80 + 40, sfm.size());

    size_t off = 0, sz = 0;
    CHECK(trp_find(trp.data(), trp.size(), "TROP.SFM", &off, &sz));
    CHECK(off == data_off && sz == sfm.size());
    CHECK(trp_find(trp.data(), trp.size(), "trop.sfm", &off, &sz));
    CHECK(!trp_find(trp.data(), trp.size(), "TROP_01.SFM", &off, &sz));
    std::vector<uint8_t> bad = trp;
    bad[0] = 0;
    CHECK(!trp_find(bad.data(), bad.size(), "TROP.SFM", &off, &sz));
    put_be64(bad, 0x80 + 40, 1u << 30);
    bad[0] = 0xDC;
    CHECK(!trp_find(bad.data(), bad.size(), "TROP.SFM", &off, &sz));   // size past the end

    const auto names = sfm_parse(std::string((const char*)trp.data() + off, sz));
    CHECK(names.size() == 3);
    if (names.size() == 3) {
        CHECK(names[0].id == 0 && names[0].type == 'P' && names[0].name == "All Done");
        CHECK(names[1].id == 1 && names[1].type == 'B' && names[1].name == "First & Best");
        CHECK(names[2].id == 12 && names[2].type == 'G' && utf8_to_wide(names[2].name) == L"無双");
    }

    const std::string json = "{\n  \"trophies\": [\n    { \"id\": 3, \"timestamp\": 1764000000 },\n"
                             "    { \"id\": 0, \"timestamp\": 1764000001 },\n    { \"id\": 3, \"timestamp\": 9 }\n  ]\n}\n";
    const auto ids = trophy_store_ids(json);
    CHECK(ids.size() == 2 && ids[0] == 3 && ids[1] == 0);
    CHECK(trophy_store_ids("{ \"trophies\": [] }").empty());
    CHECK(trophy_store_ids("").empty());
}

/* ------------------------------------------------------------------------------------ pad */
static void test_pad() {
    uint8_t d[132];
    memset(d, 0xEE, sizeof d);
    d[0] = 0; d[1] = 0; d[2] = 0; d[3] = 24;   // len
    pad_neutralize(d);
    CHECK(d[3] == 24);                         // len kept
    CHECK(pad_digital(d) == 0);
    for (int i = 4; i <= 7; i++) CHECK(d[4 + 2 * i] == 0x00 && d[4 + 2 * i + 1] == 0x80);
    for (int i = 8; i <= 19; i++) CHECK(d[4 + 2 * i] == 0 && d[4 + 2 * i + 1] == 0);
    CHECK(d[4 + 2 * 20] == 0xEE);              // sensors untouched
    pad_or_digital(d, 0x0008);                 // START
    CHECK(d[4 + 2 * 2 + 1] == 0x08 && pad_digital(d) == 0x0008);
    pad_or_digital(d, 0x4000);                 // CROSS (DIGITAL2 0x40)
    CHECK(d[4 + 2 * 3 + 1] == 0x40 && pad_digital(d) == 0x4008);
}

/* ---------------------------------------------------------------------------------- UTF-8 */
static void test_utf8() {
    const std::wstring w = L"Saud \u0633\u0639\u0648\u062F \u6226\u56FD \U0001F3C6";   // Latin, Arabic, CJK, emoji (escaped)
    CHECK(utf8_to_wide(wide_to_utf8(w)) == w);
    CHECK(wide_to_utf8(L"é") == "\xC3\xA9");
    CHECK(utf8_to_wide("\xF0\x9F\x8F\x86").size() == 2);   // surrogate pair
    CHECK(utf8_to_wide("a\xFF" "b") == L"a\xFFFD" L"b");
    CHECK(utf8_to_wide("a\xE6\x88") == L"a\xFFFD");         // truncated
}

int main() {
    test_config();
    test_settings();
    test_prompts();
    test_osk();
    test_psf();
    test_trophies();
    test_pad();
    test_utf8();
    if (g_fail) printf("%d OF %d CHECKS FAILED\n", g_fail, g_checks);
    else printf("ALL %d CHECKS PASSED\n", g_checks);
    return g_fail;
}
