/* ---------------------------------------------------------------------------------------------------------------
 * saud_missing_hle.inc -- SAUD HLE pack: firmware functions the AutoConverter found missing on
 * Samurai Warriors 3 Z (Sengoku Musou 3 Z, BLJM60313), written GENERICALLY (any title that calls them gets the
 * same behaviour). Own code from the public PS3 API contracts; no RPCS3/GPL code. Each NID below was checked
 * against the name hash (nid_database.compute_nid) on 2026-12-02.
 *
 * Name                         | NID        | What it does                                  | Status
 * cellSailPlayerSetParameter   | 0x5F7C7A6F | set movie-player parameters before playback    | here: values stored, CELL_OK. TODO: apply them to the player
 * cellSailDescriptorOpen       | 0xC044FAB1 | open a movie file (descriptor) for reading     | implemented in strikeforce_movie.inc (real movie player)
 * cellSailDescriptorSetEs      | 0x0D0C2F0C | select a picture/sound elementary stream       | implemented in strikeforce_movie.inc
 * cellSailSoundAdapterGetFrame | 0x7EB8D6B5 | pull the current sound frame of the movie      | implemented in strikeforce_movie.inc
 * SJISstoUTF8s                 | 0x33435818 | convert Shift-JIS text to UTF-8                | here: real conversion through Windows (CP932)
 * l10n_get_converter           | 0xCC1633CC | get an encoding converter (e.g. SJIS -> UTF-8) | here: real, every PS3 encoding Windows supports
 * l10n_convert_str             | 0xA298CAD2 | convert text with an l10n_get_converter result | here: real conversion
 * sys_prx_register_library     | 0x42B23552 | register a module's export library             | here: real registry of well-formed export entries (2026-12-02)
 *
 * Off switch: SAUD_MISSING_HLE_OFF=1 (the functions go back to the runtime's "faked CELL_OK").
 * Needs: vm_base, ppu_context, ps3_hle_register_ctx (already declared by strikeforce_lfqueue.inc earlier in the pack).
 * -------------------------------------------------------------------------------------------------------------*/
#include <windows.h>     /* MultiByteToWideChar / WideCharToMultiByte: OS code pages (CP932 = Shift-JIS) */
#include <vector>
#include <map>
#include <string>
namespace saud_hle {
static inline uint8_t* G(uint32_t ea) { return vm_base + ea; }
static inline uint32_t r32(uint32_t ea) { uint32_t v; memcpy(&v, G(ea), 4); return _byteswap_ulong(v); }
static inline void w32(uint32_t ea, uint32_t v) { v = _byteswap_ulong(v); memcpy(G(ea), &v, 4); }
static inline void ret(ppu_context* ctx, uint32_t v) { ctx->gpr[3] = (uint64_t)(int64_t)(int32_t)v; }
static std::atomic<unsigned> g_log{0};

/* ---------------------------------------------------------------- cellSail */
/* s32 cellSailPlayerSetParameter(CellSailPlayer* pSelf, s32 parameterType, u64 param0, u64 param1) */
static std::mutex g_param_mu;
static std::map<std::pair<uint32_t, int32_t>, std::pair<uint64_t, uint64_t>> g_params;
static void h_player_set_parameter(ppu_context* ctx)
{
    const uint32_t self = (uint32_t)ctx->gpr[3]; const int32_t type = (int32_t)ctx->gpr[4];
    { std::lock_guard<std::mutex> l(g_param_mu); g_params[{self, type}] = {ctx->gpr[5], ctx->gpr[6]}; }
    if (g_log++ < 32)
        fprintf(stderr, "[saud-hle] cellSailPlayerSetParameter(player=0x%08X type=%d p0=0x%llX p1=0x%llX) stored\n",
                self, type, (unsigned long long)ctx->gpr[5], (unsigned long long)ctx->gpr[6]);
    /* TODO: apply the parameter to the movie player in strikeforce_movie.inc (e.g. post-processing / audio
     * format types); today the player uses its own defaults, which is what the stable Strikeforce build does. */
    ret(ctx, 0);
}

/* ---------------------------------------------------------------- cellL10n */
/* PS3 L10N encoding ids -> Windows code page (0 = UTF-16/32 family handled by hand, -1 = not available).
 * The order is the PS3 libl10n enum: UTF8 0, UTF16 1, UTF32 2, UCS2 3, UCS4 4, ISO-8859-1..10 5..14, -11 15, -13 16,
 * -14 17, -15 18, -16 19, CP437 20, CP850 21, CP863 22, CP866 23, CP932 24, CP936 25, CP949 26, CP950 27, CP1251 28,
 * CP1252 29, EUC-CN 30, EUC-JP 31, EUC-KR 32, ISO-2022-JP 33, ARIB 34, HZ 35, GB18030 36, RIS-506 37, CP852 38,
 * CP1250 39, CP737 40, CP1253 41, CP857 42, CP1254 43, CP775 44, CP1257 45, CP855 46, CP858 47, CP860 48, CP861 49,
 * CP865 50, CP869 51. Evidence: SW3Z (Japanese) asks l10n_get_converter(24 -> 0) = CP932 -> UTF-8 (2026-12-02).
 * NOTE: ps3recomp libs/font/cellL10n.h numbers these differently (SHIFT_JIS = 4, no id 24): that table is not used. */
enum { U8 = 0, U16 = 1, U32 = 2, UCS2 = 3, UCS4 = 4, SJIS = 24 };
static int codepage(uint32_t enc)
{
    static const int cp[52] = {
        65001, 0, 0, 0, 0,                                                     /* 0..4  UTF8 UTF16 UTF32 UCS2 UCS4 */
        28591, 28592, 28593, 28594, 28595, 28596, 28597, 28598, 28599, -1,    /* 5..14 ISO-8859-1..10 */
        874, 28603, -1, 28605, -1,                                             /* 15..19 ISO-8859-11,13,14,15,16 */
        437, 850, 863, 866, 932, 936, 949, 950, 1251, 1252,                    /* 20..29 */
        51936, 20932, 51949, 50220, -1, 52936, 54936, -1,                      /* 30..37 EUC-CN EUC-JP EUC-KR ISO-2022-JP ARIB HZ GB18030 RIS-506 */
        852, 1250, 737, 1253, 857, 1254, 775, 1257, 855, 858, 860, 861, 865, 869};   /* 38..51 */
    return enc < 52 ? cp[enc] : -1;
}
static int unit(uint32_t enc) { return enc == U16 || enc == UCS2 ? 2 : (enc == U32 || enc == UCS4) ? 4 : 1; }
/* these Windows code pages reject MB_ERR_INVALID_CHARS / WC_NO_BEST_FIT_CHARS (flags must be 0) */
static bool no_flags(int cp) { return cp == 50220 || cp == 52936 || cp == 54936 || cp == 65001; }
enum { OK = 0, SRC_ILLEGAL = 1, DST_EXHAUSTED = 2, CONVERTER_UNKNOWN = 3 };

/* src (guest, n units of enc) -> host UTF-16; false = illegal input */
static bool decode(uint32_t enc, uint32_t src, uint32_t n, std::vector<wchar_t>& out)
{
    out.clear();
    if (enc == U16 || enc == UCS2) {
        for (uint32_t i = 0; i < n; i++) { uint16_t c; memcpy(&c, G(src + 2 * i), 2); c = _byteswap_ushort(c);
            if (enc == UCS2 && c >= 0xD800 && c <= 0xDFFF) return false; out.push_back((wchar_t)c); }
        return true;
    }
    if (enc == U32 || enc == UCS4) {
        for (uint32_t i = 0; i < n; i++) { uint32_t c = r32(src + 4 * i);
            if (c > 0x10FFFF || (c >= 0xD800 && c <= 0xDFFF)) return false;
            if (c >= 0x10000) { c -= 0x10000; out.push_back((wchar_t)(0xD800 + (c >> 10))); out.push_back((wchar_t)(0xDC00 + (c & 0x3FF))); }
            else out.push_back((wchar_t)c); }
        return true;
    }
    if (!n) return true;
    const int cp = codepage(enc);
    const DWORD fl = (cp == 65001 || !no_flags(cp)) ? MB_ERR_INVALID_CHARS : 0;   /* UTF-8 accepts the flag */
    const int w = MultiByteToWideChar(cp, fl, (const char*)G(src), (int)n, nullptr, 0);
    if (w <= 0) return false;
    out.resize(w);
    MultiByteToWideChar(cp, fl, (const char*)G(src), (int)n, out.data(), w);
    return true;
}

/* host UTF-16 -> bytes/units of enc (host byte order for the guest: big-endian for 16/32-bit units) */
static bool encode(uint32_t enc, const std::vector<wchar_t>& in, std::vector<uint8_t>& out)
{
    out.clear();
    if (enc == U16 || enc == UCS2) {
        for (wchar_t c : in) { if (enc == UCS2 && c >= 0xD800 && c <= 0xDFFF) return false;
            out.push_back((uint8_t)(c >> 8)); out.push_back((uint8_t)c); }
        return true;
    }
    if (enc == U32 || enc == UCS4) {
        for (size_t i = 0; i < in.size(); i++) { uint32_t c = in[i];
            if (c >= 0xD800 && c <= 0xDBFF && i + 1 < in.size()) { c = 0x10000 + ((c - 0xD800) << 10) + (in[i + 1] - 0xDC00); i++; }
            for (int s = 24; s >= 0; s -= 8) out.push_back((uint8_t)(c >> s)); }
        return true;
    }
    if (in.empty()) return true;
    const int cp = codepage(enc); BOOL lost = FALSE;
    const bool nf = no_flags(cp);
    const DWORD fl = nf ? 0 : WC_NO_BEST_FIT_CHARS;
    const int b = WideCharToMultiByte(cp, fl, in.data(), (int)in.size(), nullptr, 0, nullptr, nf ? nullptr : &lost);
    if (b <= 0) return false;
    out.resize(b);
    WideCharToMultiByte(cp, fl, in.data(), (int)in.size(), (char*)out.data(), b, nullptr, nf ? nullptr : &lost);
    return !lost;
}

/* common body: src_len / dst_len are guest u32* in units of their encodings; dst == 0 = size query */
static uint32_t convert(uint32_t se, uint32_t de, uint32_t src, uint32_t pslen, uint32_t dst, uint32_t pdlen)
{
    if (codepage(se) < 0 || codepage(de) < 0 || !pslen || !pdlen) return CONVERTER_UNKNOWN;
    std::vector<wchar_t> wide; std::vector<uint8_t> bytes;
    if (!decode(se, src, r32(pslen), wide) || !encode(de, wide, bytes)) return SRC_ILLEGAL;
    const uint32_t u = (uint32_t)unit(de), need = (uint32_t)(bytes.size() / u);
    if (dst) {
        const uint32_t cap = r32(pdlen);
        if (need > cap) { memcpy(G(dst), bytes.data(), (size_t)cap * u); w32(pdlen, cap); return DST_EXHAUSTED; }
        memcpy(G(dst), bytes.data(), bytes.size());
    }
    w32(pdlen, need);
    return OK;
}

/* s32 SJISstoUTF8s(const u8* src, u32* src_len, u8* dst, u32* dst_len) */
static void h_sjis_to_utf8s(ppu_context* ctx)
{
    const uint32_t r = convert(SJIS, U8, (uint32_t)ctx->gpr[3], (uint32_t)ctx->gpr[4], (uint32_t)ctx->gpr[5], (uint32_t)ctx->gpr[6]);
    if (g_log++ < 32) fprintf(stderr, "[saud-hle] SJISstoUTF8s -> %u\n", r);
    ret(ctx, r);
}
/* s32 SJISstoUCS2s(const u8* src, u32* src_len, u16* dst, u32* dst_len)  -- NID 0xF9B1896D (name hash checked);
 * SW3Z calls it in battle (2026-12-02, it was an unresolved import faked as CELL_OK) */
static void h_sjis_to_ucs2s(ppu_context* ctx)
{
    const uint32_t r = convert(SJIS, UCS2, (uint32_t)ctx->gpr[3], (uint32_t)ctx->gpr[4], (uint32_t)ctx->gpr[5], (uint32_t)ctx->gpr[6]);
    if (g_log++ < 32) fprintf(stderr, "[saud-hle] SJISstoUCS2s -> %u\n", r);
    ret(ctx, r);
}
/* l10n_conv_t l10n_get_converter(u32 src_code, u32 dst_code): descriptor = (src << 8) | dst, -1 = unavailable */
static void h_get_converter(ppu_context* ctx)
{
    const uint32_t s = (uint32_t)ctx->gpr[3], d = (uint32_t)ctx->gpr[4];
    const bool ok = codepage(s) >= 0 && codepage(d) >= 0;
    if (g_log++ < 32) fprintf(stderr, "[saud-hle] l10n_get_converter(%u -> %u) -> %s\n", s, d, ok ? "ok" : "unavailable");
    ret(ctx, ok ? ((s << 8) | d) : 0xFFFFFFFFu);
}
/* s32 l10n_convert_str(l10n_conv_t cd, const void* src, u32* src_len, void* dst, u32* dst_len) */
static void h_convert_str(ppu_context* ctx)
{
    const int32_t cd = (int32_t)ctx->gpr[3];
    if (cd < 0) { ret(ctx, CONVERTER_UNKNOWN); return; }
    const uint32_t r = convert((uint32_t)cd >> 8, (uint32_t)cd & 0xFF, (uint32_t)ctx->gpr[4], (uint32_t)ctx->gpr[5],
                               (uint32_t)ctx->gpr[6], (uint32_t)ctx->gpr[7]);
    if (g_log++ < 32) fprintf(stderr, "[saud-hle] l10n_convert_str(cd=0x%X) -> %u\n", cd, r);
    ret(ctx, r);
}

/* ---------------------------------------------------------------- sysPrxForUser */
/* s32 sys_prx_register_library(void* library), NID 0x42B23552 (LV2 syscall 486, which the runtime's LV2 table
 * names but does not implement): register a module's export library, so that modules loaded later can link their
 * imports against it. `library` is the module's export entry (.lib.ent, 0x1C bytes, big-endian):
 *   +0x00 u8 size (0x1C)  +0x01 u8 -  +0x02 u16 version  +0x04 u16 attributes  +0x06 u16 functions
 *   +0x08 u16 variables  +0x0A u16 TLS variables  +0x0C u8 hash  +0x0D u8 TLS hash  +0x0E u16 -
 *   +0x10 u32 name (C string)  +0x14 u32 NID table  +0x18 u32 address table
 * A well-formed entry is recorded (name, counts, tables) and CELL_OK returned: that is the registration. The
 * registry has no consumer yet because this runtime loads no guest PRX modules (no sys_prx_load_module), which
 * the log says. Anything that is not a well-formed entry is refused with EINVAL and its first bytes are logged,
 * never accepted blindly. Samurai Warriors 3 Z's CRT calls it only when a .bss pointer it checks is set, which it
 * never is (2026-12-02), so this is not on its boot path. */
struct prx_library { std::string name; uint16_t version, attributes, functions, variables; uint32_t nids, addrs, entry; };
static std::mutex g_prx_mu;
static std::vector<prx_library> g_prx_libs;
static bool guest_range(uint32_t ea, uint32_t n) { return ea >= 0x10000u && ea < 0xF0000000u && ea + n > ea; }
static void h_prx_register_library(ppu_context* ctx)
{
    const uint32_t lib = (uint32_t)ctx->gpr[3];
    const uint32_t EINVAL_ = 0x80010002u;
    if (!lib || !guest_range(lib, 0x1C) || G(lib)[0] != 0x1C) {
        fprintf(stderr, "[saud-hle] sys_prx_register_library(0x%08X): not a 0x1C-byte export entry -> EINVAL\n", lib);
        if (lib && guest_range(lib, 16)) {
            fprintf(stderr, "[saud-hle]   bytes:");
            for (int i = 0; i < 16; i++) fprintf(stderr, " %02X", G(lib)[i]);
            fprintf(stderr, "\n");
        }
        ret(ctx, EINVAL_);
        return;
    }
    auto r16 = [](uint32_t ea) { uint16_t v; memcpy(&v, G(ea), 2); return _byteswap_ushort(v); };
    prx_library L;
    L.version = r16(lib + 2); L.attributes = r16(lib + 4); L.functions = r16(lib + 6); L.variables = r16(lib + 8);
    const uint32_t name = r32(lib + 0x10); L.nids = r32(lib + 0x14); L.addrs = r32(lib + 0x18); L.entry = lib;
    const uint32_t n = (uint32_t)L.functions + L.variables + r16(lib + 0x0A);
    if ((name && !guest_range(name, 1)) || (n && (!guest_range(L.nids, 4 * n) || !guest_range(L.addrs, 4 * n)))) {
        fprintf(stderr, "[saud-hle] sys_prx_register_library(0x%08X): name/NID/address table outside guest memory -> EINVAL\n", lib);
        ret(ctx, EINVAL_);
        return;
    }
    if (name) { const char* s = (const char*)G(name); L.name.assign(s, strnlen(s, 128)); }
    {
        std::lock_guard<std::mutex> l(g_prx_mu);
        for (const prx_library& o : g_prx_libs)
            if (o.entry == lib) { ret(ctx, 0); return; }     /* the same entry again: already registered */
        g_prx_libs.push_back(L);
    }
    fprintf(stderr, "[saud-hle] sys_prx_register_library: '%s' v%u registered (%u functions, %u variables, NIDs @0x%08X); "
            "no guest PRX module is loaded by this runtime, so nothing links against it yet\n",
            L.name.empty() ? "(unnamed)" : L.name.c_str(), L.version, L.functions, L.variables, L.nids);
    ret(ctx, 0);
}
}  /* namespace saud_hle */

static void saud_register_missing_overrides(void)
{
    const char* e = getenv("SAUD_MISSING_HLE_OFF");
    if (e && *e && *e != '0') { fprintf(stderr, "[saud-hle] SAUD_MISSING_HLE_OFF=1: missing-function pack not registered\n"); return; }
    ps3_hle_register_ctx(0x5F7C7A6Fu, "cellSailPlayerSetParameter[saud]", saud_hle::h_player_set_parameter);
    ps3_hle_register_ctx(0x33435818u, "SJISstoUTF8s[saud]", saud_hle::h_sjis_to_utf8s);
    ps3_hle_register_ctx(0xF9B1896Du, "SJISstoUCS2s[saud]", saud_hle::h_sjis_to_ucs2s);
    ps3_hle_register_ctx(0xCC1633CCu, "l10n_get_converter[saud]", saud_hle::h_get_converter);
    ps3_hle_register_ctx(0xA298CAD2u, "l10n_convert_str[saud]", saud_hle::h_convert_str);
    ps3_hle_register_ctx(0x42B23552u, "sys_prx_register_library[saud]", saud_hle::h_prx_register_library);
    /* 0xC044FAB1 cellSailDescriptorOpen, 0x0D0C2F0C cellSailDescriptorSetEs, 0x7EB8D6B5 cellSailSoundAdapterGetFrame:
     * registered by sf_register_movie_overrides() (strikeforce_movie.inc, real playback). */
    fprintf(stderr, "[saud-hle] missing-function pack registered (cellSail SetParameter, SJISstoUTF8s, l10n_get_converter, "
            "l10n_convert_str, sys_prx_register_library)\n");
}
