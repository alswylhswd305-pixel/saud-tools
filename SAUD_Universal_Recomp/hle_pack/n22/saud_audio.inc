/* SAUD Audio Tool HLE (saud_audio.inc, SAUD AutoConverter 2026-12-02). Included after strikeforce_movie.inc and
 * strikeforce_audioout.inc; saud_register_audio_overrides() is registered FIRST (the HLE table keeps the first
 * registration of a NID), so these wrap the n22 handlers, which stay unchanged and are called from here.
 *
 * 1. cellSailSoundAdapterGetFrame (0x7EB8D6B5) -> sf_movie::h_snd_get_frame, then:
 *    a. mono movie streams: the player hands a 1-channel stream as 2 ch with the right channel left at zero
 *       (audio_out copies source channel c into output c). The served block gets R = L, as the game was told
 *       the stream is 2CH_LR. movie098 (KOEI logo, 1 ch) decodes to exact zeros, so it stays silent either way.
 *    b. the block the game was just given is folded to stereo and handed to saud_audio_tap_push() (runtime layer
 *       saud_cellAudio.obj, [saud-movietap]), which mixes it ONLY while the game's own output is silent during the
 *       movie and stops for the rest of the movie when the game's output turns audible: the movie is heard once.
 *       6 ch (handed as L C R Ls Rs LFE, layout 8): L = .7071 L + .5 C + .5 Ls, R = .7071 R + .5 C + .5 Rs, no LFE
 *       (the same weights as the [sf-mix1801] 7.1 port downmix).
 *    c. SAUD_AUDIO_DIAG=1 (log only): the caller, the movie object (pSelf - 0x440 in KTGL titles) and, when found
 *       on the caller's registers/stack, the Koei Tecmo "Ksl" sound object that owns the movie callback (+0x378 =
 *       movie object): callback, stream voice, channel count returned/allowed, ring positions.
 * 2. cellAudioOutGetState (0xF4E3CAA0): as n22 (ENABLED, LPCM 2ch 48 kHz), but downMixer = TYPE_A, because the host
 *    really folds every multichannel port to stereo ([sf-mix1801]); n22 said NONE.
 *    cellAudioOutGetDeviceInfo (0x7663E368): as n22, latency = the host's real output latency (device queue cap +
 *    stream latency, saud_audio_host_latency_ms) once the device is open; n22 said 13.
 *    SAUD_AO_STATE=legacy: the n22 answers unchanged.
 * Links with either cellAudio object: without saud_cellAudio.obj the tap/latency calls resolve to no-op fallbacks. */
extern "C" void saud_audio_tap_push(unsigned session, const float* stereo, int frames);
extern "C" int  saud_audio_host_latency_ms(void);
extern "C" void saud_audio_tap_push_absent(unsigned session, const float* stereo, int frames) { (void)session; (void)stereo; (void)frames; }
extern "C" int  saud_audio_host_latency_ms_absent(void) { return 0; }
#pragma comment(linker, "/alternatename:saud_audio_tap_push=saud_audio_tap_push_absent")
#pragma comment(linker, "/alternatename:saud_audio_host_latency_ms=saud_audio_host_latency_ms_absent")

namespace saud_audio {
static inline uint32_t rbe32(uint32_t ea) { uint32_t v; memcpy(&v, vm_base + ea, 4); return _byteswap_ulong(v); }
static inline float    rbef(uint32_t ea)  { uint32_t v = rbe32(ea); float f; memcpy(&f, &v, 4); return f; }
static inline void     wbe32(uint32_t ea, uint32_t v) { v = _byteswap_ulong(v); memcpy(vm_base + ea, &v, 4); }
static bool readable(uint32_t ea, uint32_t len)
{
    if (ea < 0x10000u || ea > 0xF0000000u) return false;
    MEMORY_BASIC_INFORMATION mbi;
    if (!VirtualQuery(vm_base + ea, &mbi, sizeof mbi)) return false;
    if (mbi.State != MEM_COMMIT || (mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD))) return false;
    return (uint8_t*)mbi.BaseAddress + mbi.RegionSize >= vm_base + ea + len;
}
static bool legacy_ao()
{
    static int v = -1;
    if (v < 0) { const char* e = getenv("SAUD_AO_STATE"); v = (e && !_stricmp(e, "legacy")) ? 1 : 0; }
    return v != 0;
}
static bool diag_on()
{
    static int v = -1;
    if (v < 0) { const char* e = getenv("SAUD_AUDIO_DIAG"); v = (e && *e && *e != '0') ? 1 : 0; }
    return v != 0;
}

static const void* s_last_mv = nullptr;
static unsigned s_serial = 0;
static unsigned long long s_ok = 0, s_mono_fixed = 0;
static uint32_t s_ksl = 0;

/* movie sound polls per player session: how often the game asks for movie PCM (one per audio event = 187.5/s) and how
 * many the player served. Read by saud.audio_tool (double audio events show as ~375/s with half refused). */
static uint32_t s_poll_sess = 0;
static unsigned long long s_poll_calls = 0, s_poll_ok = 0;
static unsigned long long s_poll_t0 = 0, s_poll_t1 = 0;
static void poll_report(const char* why)
{
    if (!s_poll_calls) return;
    const double sec = (double)(s_poll_t1 - s_poll_t0) / 1000.0;
    fprintf(stderr, "[saud-audio] movie session %u GetFrame polls (%s): calls %llu served %llu refused %llu over %.2f s = %.1f calls/s "
                    "(audio blocks/s 187.5)\n", s_poll_sess, why, s_poll_calls, s_poll_ok, s_poll_calls - s_poll_ok, sec,
            sec > 0.0 ? (double)s_poll_calls / sec : 0.0);
}

/* KTGL Ksl sound object: +0x378 = the movie object passed to the movie callback (+0x37C = callback OPD). */
static uint32_t find_ksl(ppu_context* ctx, uint32_t mo)
{
    if (s_ksl && readable(s_ksl + 0x370, 0x40) && rbe32(s_ksl + 0x378) == mo) return s_ksl;
    for (int r = 14; r < 32; r++) {
        const uint32_t c = (uint32_t)ctx->gpr[r];
        if (!(c & 3) && readable(c + 0x370, 0x40) && rbe32(c + 0x378) == mo) return s_ksl = c;
    }
    const uint32_t sp = (uint32_t)ctx->gpr[1];
    for (uint32_t off = 0; off < 0x800; off += 4) {
        if (!readable(sp + off, 4)) break;
        const uint32_t c = rbe32(sp + off);
        if (!(c & 3) && readable(c + 0x370, 0x40) && rbe32(c + 0x378) == mo) return s_ksl = c;
    }
    return 0;
}

static void diag(ppu_context* ctx, uint32_t self, int rc, int n, int ch)
{
    static unsigned long long calls = 0;
    calls++;
    if (!(calls <= 4 || calls % 256 == 0)) return;
    const uint32_t mo = self >= 0x440 ? self - 0x440 : 0;
    char fmt[64] = "-";
    if (mo && readable(mo + 0x688, 8))
        snprintf(fmt, sizeof fmt, "fmt[+688]=%02X %02X %02X %02X", vm_base[mo + 0x688], vm_base[mo + 0x689], vm_base[mo + 0x68A], vm_base[mo + 0x68B]);
    const uint32_t k = mo ? find_ksl(ctx, mo) : 0;
    if (!k) {
        fprintf(stderr, "[saud-audio-diag] get_frame#%llu rc=0x%X n=%d ch=%d lr=0x%08X self=0x%08X movie_obj=0x%08X %s ksl=not found\n",
                calls, (unsigned)rc, n, ch, (uint32_t)ctx->lr, self, mo, fmt);
        return;
    }
    fprintf(stderr, "[saud-audio-diag] get_frame#%llu rc=0x%X n=%d ch=%d lr=0x%08X self=0x%08X movie_obj=0x%08X %s ksl=0x%08X"
                    " cb=0x%08X ctr=%u voice=0x%08X buf=0x%08X last_ch=%d max_ch=%d pos=%u/%u ring=0x%08X out_ch[+108]=%u\n",
            calls, (unsigned)rc, n, ch, (uint32_t)ctx->lr, self, mo, fmt, k, rbe32(k + 0x37C), rbe32(k + 0x380), rbe32(k + 0x384),
            rbe32(k + 0x388), (int)rbe32(k + 0x38C), (int)rbe32(k + 0x390), rbe32(k + 0x394), rbe32(k + 0x398), rbe32(k + 0x39C),
            readable(k + 0x108, 4) ? rbe32(k + 0x108) : 0u);
    fflush(stderr);
}

static void h_get_frame(ppu_context* ctx)
{
    const uint32_t self = (uint32_t)ctx->gpr[3];
    const int n = (int)(uint32_t)ctx->gpr[4] > 0 && (int)(uint32_t)ctx->gpr[4] <= 2048 ? (int)(uint32_t)ctx->gpr[4] : sf_movie::AUDIO_BLOCK;
    const uint32_t info = (uint32_t)ctx->gpr[5];
    sf_movie::h_snd_get_frame(ctx);
    const int rc = (int)(int32_t)(uint32_t)ctx->gpr[3];
    if (sf_movie::g.mv && sf_movie::g.session) {
        const unsigned long long now = GetTickCount64();
        if (sf_movie::g.session != s_poll_sess) {
            poll_report("movie changed");
            s_poll_sess = sf_movie::g.session; s_poll_calls = s_poll_ok = 0; s_poll_t0 = now;
        }
        s_poll_calls++; if (rc >= 0) s_poll_ok++; s_poll_t1 = now;
        if ((s_poll_calls & 511) == 0) poll_report("so far");
    }
    sf_movie::Movie* mv = sf_movie::g.mv;
    if (rc < 0 || !info || !mv) { if (diag_on() && rc >= 0) diag(ctx, self, rc, n, 0); return; }
    const uint32_t buf = rbe32(info);
    const int ch = mv->ch;
    if (!buf || ch < 1 || ch > 8 || !readable(buf, (uint32_t)(n * ch * 4))) return;
    /* a new movie = a new player session (OpenStream); the Movie pointer alone is not enough: the next movie is often
     * allocated at the address the previous one was freed from (SW3Z movie099 -> movie097) */
    static uint32_t s_last_session = 0;
    if (mv != s_last_mv || sf_movie::g.session != s_last_session) {
        s_last_mv = mv; s_last_session = sf_movie::g.session; s_serial++;
        const int src = mv->aidx >= 0 && mv->aidx < (int)mv->pi.streams.size() ? mv->pi.streams[mv->aidx].ch : -1;
        fprintf(stderr, "[saud-audio] movie session %u: %d ch handed (stream header %d ch)%s, PCM also offered to the host movie tap\n",
                s_serial, ch, src, (src == 1 && ch == 2) ? ", mono: right channel = left" : "");
    }
    /* a. mono stream handed as 2 ch: R = L in the block the game reads */
    const bool mono = ch == 2 && mv->aidx >= 0 && mv->aidx < (int)mv->pi.streams.size() && mv->pi.streams[mv->aidx].ch == 1;
    if (mono) { for (int s = 0; s < n; s++) wbe32(buf + (uint32_t)(s * 2 + 1) * 4, rbe32(buf + (uint32_t)(s * 2) * 4)); s_mono_fixed++; }
    /* b. stereo fold for the host tap */
    static float st[2048 * 2];
    for (int s = 0; s < n; s++) {
        const uint32_t b = buf + (uint32_t)(s * ch) * 4;
        float l, r;
        if (ch == 1) { l = r = rbef(b); }
        else if (ch == 6) {   /* handed as L C R Ls Rs LFE (offsets 0 4 8 12 16 20) */
            const float c = rbef(b + 4) * 0.5f;
            l = rbef(b + 0) * 0.7071f + c + rbef(b + 12) * 0.5f;
            r = rbef(b + 8) * 0.7071f + c + rbef(b + 16) * 0.5f;
        }
        else if (ch == 8) {   /* decoder unit order L R | C | Ls Rs | Lb Rb | LFE (not verified in a title yet) */
            const float c = rbef(b + 8) * 0.5f;
            l = rbef(b) * 0.7071f + c + (rbef(b + 12) + rbef(b + 20)) * 0.5f;
            r = rbef(b + 4) * 0.7071f + c + (rbef(b + 16) + rbef(b + 24)) * 0.5f;
        }
        else { l = rbef(b); r = rbef(b + 4); }
        st[s * 2 + 0] = l; st[s * 2 + 1] = r;
    }
    s_ok++;
    saud_audio_tap_push(s_serial, st, n);
    if (diag_on()) diag(ctx, self, rc, n, ch);
}

static void h_get_state(ppu_context* ctx)
{
    if (legacy_ao()) { sf_ao::hle_get_state(ctx); return; }
    const uint32_t audioOut = (uint32_t)ctx->gpr[3], idx = (uint32_t)ctx->gpr[4], st = (uint32_t)ctx->gpr[5];
    sf_ao::hle_get_state(ctx);                       /* n22 answer (and its checks) first */
    if ((uint32_t)ctx->gpr[3] != 0 || !st) return;
    sf_lfq::w32(st + 8, 1);                          /* downMixer TYPE_A: the host folds 6/8 ch ports to stereo */
    fprintf(stderr, "[saud-ao] GetState(out=%u, dev=%u): downMixer TYPE_A (host folds multichannel ports to stereo); SAUD_AO_STATE=legacy for 0\n",
            audioOut, idx);
}
static void h_get_device_info(ppu_context* ctx)
{
    const uint32_t info = (uint32_t)ctx->gpr[5];
    sf_ao::hle_get_device_info(ctx);
    if (legacy_ao() || (uint32_t)ctx->gpr[3] != 0 || !info) return;
    const int ms = saud_audio_host_latency_ms();
    if (ms > 0 && ms < 1000) {
        sf_lfq::w16(info + 6, (uint16_t)ms);
        fprintf(stderr, "[saud-ao] GetDeviceInfo: latency %d ms (host device queue cap + stream latency), n22 said 13\n", ms);
    } else
        fprintf(stderr, "[saud-ao] GetDeviceInfo: host device not open yet, latency left at 13\n");
}
} /* namespace saud_audio */

static void saud_register_audio_overrides(void)
{
    ps3_hle_register_ctx(0x7EB8D6B5u, "cellSailSoundAdapterGetFrame[saud-audio]", saud_audio::h_get_frame);
    ps3_hle_register_ctx(0xF4E3CAA0u, "cellAudioOutGetState[saud-ao]", saud_audio::h_get_state);
    ps3_hle_register_ctx(0x7663E368u, "cellAudioOutGetDeviceInfo[saud-ao]", saud_audio::h_get_device_info);
    fprintf(stderr, "[saud-audio] HLE: Sail GetFrame (mono fix + host movie tap feed), AudioOut GetState/GetDeviceInfo aligned with the host path%s\n",
            saud_audio::legacy_ao() ? " (SAUD_AO_STATE=legacy: n22 answers)" : "");
}
