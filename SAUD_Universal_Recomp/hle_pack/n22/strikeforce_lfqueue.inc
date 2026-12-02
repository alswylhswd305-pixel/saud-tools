/* ---------------------------------------------------------------------------
 * Strikeforce port override: SPURS LFQueue (PPU -> SPU), port-local, SDK untouched.
 *
 * v0.20.0 has no _cellSpursLFQueuePushBody (NID 0x8A85674D): it is faked as
 * CELL_OK, nothing is pushed, and the game's SPU consumer spins on GETLLAR of
 * the queue line forever. Its _cellSpursLFQueueInitialize writes depth at
 * +0x0C, i.e. into push1.m_h7/m_h8 of the SDK's CellSyncLFQueue layout,
 * which this title's SPU consumer reads as the push-reserve counter.
 *
 * Clean-room from the public CellSyncLFQueue layout (0x00 pop1 h1..h4,
 * 0x08 push1 h5..h8, 0x10 size, 0x14 depth, 0x18 buffer u64, 0x20 bs[4],
 * 0x24 direction, 0x28 v1, 0x2C init, 0x30 push2, 0x50 pop2, 0x70 eaSignal)
 * and Saud's earlier Workbench findings. Single serialized PPU producer:
 * reserve (h8) and complete (h5) advance together. No consumer signal is
 * sent (the observed consumer polls the line). Blocking push waits by
 * yielding. Not a general implementation.
 * -----------------------------------------------------------------------*/
#include <atomic>
#include <mutex>
#include <thread>
#include <chrono>
#include "ppu_context.h"
extern "C" uint8_t* vm_base;
extern "C" void spu_lockline_lock(void);
extern "C" void spu_lockline_unlock(void);
extern "C" void spu_coh_notify_write(uint32_t ea);
extern "C" void spu_taskset_signal_task(uint32_t taskset_ea, uint32_t taskId);
extern "C" void (*g_sf_clothv2_wait_hook)(uint32_t, uint32_t, uint32_t, const uint8_t*);  /* SPURS_CLOTHV2 (spu_channels.c) */
extern "C" void (*g_sf_clothv2_line_hook)(uint32_t);                                   /* SPURS_CLOTHV2 (spu_channels.c) */
extern "C" void (*g_sf_clothv2_put_hook)(int, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, const uint8_t*);  /* SPURS_CLOTHV2 (spu_channels.c) */
#include <cstdlib>
#include <cstdio>
extern "C" void ps3_hle_register_ctx(uint32_t nid, const char* name, void (*fn)(ppu_context*));
#include "strikeforce_diag.inc"   /* SF_DIAG=1 read-only watcher (diagnosis only) */

namespace sf_lfq {
static const uint32_t E_AGAIN = 0x80410901u, E_INVAL = 0x80410902u, E_PERM = 0x80410909u,
                      E_STAT = 0x8041090Fu, E_ALIGN = 0x80410910u, E_NULL = 0x80410911u;
static inline uint8_t* P(uint32_t ea) { return vm_base + ea; }
static inline uint16_t r16(uint32_t ea) { uint8_t* p = P(ea); return (uint16_t)((p[0] << 8) | p[1]); }
static inline uint32_t r32(uint32_t ea) { uint8_t* p = P(ea); return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | p[3]; }
static inline void w16(uint32_t ea, uint16_t v) { uint8_t* p = P(ea); p[0] = (uint8_t)(v >> 8); p[1] = (uint8_t)v; }
static inline void w32(uint32_t ea, uint32_t v) { uint8_t* p = P(ea); p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v; }
static inline void w64(uint32_t ea, uint64_t v) { w32(ea, (uint32_t)(v >> 32)); w32(ea + 4, (uint32_t)v); }
static std::mutex g_push_mu;
static std::atomic<unsigned> g_init_n{0}, g_push_n{0}, g_full_n{0};
/* [sf-blackhang] LOG-ONLY: SF_LFQ_LOG_MAX=<n> sets the cap of the [sf-lfq]/[sf-lfq2]
 * lines (0 = no cap; unset = the old caps) and turns on the SPU-side queue line watch. */
static long sf_lfq_max() { static long v = -2; if (v == -2) { const char* e = getenv("SF_LFQ_LOG_MAX"); long x = e ? strtol(e, nullptr, 0) : -1; if (x < -1) x = -1; v = x; if (e) fprintf(stderr, "[sf-lfq] SF_LFQ_LOG_MAX=%ld (0 = no cap) + SPU-side queue line watch\n", v); } return v; }
static bool sf_lfq_cap(unsigned n, unsigned def) { const long m = sf_lfq_max(); if (m < 0) return n < def; if (m == 0) return true; return n < (unsigned long)m; }
extern "C" void sf_lfq_spu_register(uint32_t q, uint32_t owner, uint32_t depth, uint32_t dir, long max);
/* ---- SPURS_CLOTHV2=1 (build 1775_clothv2): LOG-ONLY cloth / LFQueue diagnostics.
 * Every path below is gated on cv2_on(); with the variable unset nothing here
 * runs, nothing is registered and no guest or host state changes. Even when set,
 * the code only READS guest memory and prints; it writes no guest state and
 * changes no return value. Clean-room (public CellSyncLFQueue line layout). */
static const uint32_t CV2_CLOTH_TS = 0x14C02A80u;
static const uint32_t CV2_CSTS_SIGNALLED = 0x40u;   /* spurs_taskset.h CSTS_SIGNALLED */
static int cv2_on()
{
    static int s = -1;
    if (s < 0) { const char* e = getenv("SPURS_CLOTHV2"); s = (e && *e && *e != '0') ? 1 : 0; }
    return s;
}
static unsigned long long cv2_ms()
{
    using namespace std::chrono;
    return (unsigned long long)duration_cast<milliseconds>(steady_clock::now().time_since_epoch()).count();
}
#define CV2_MAXQ 64
struct Cv2Q {
    std::atomic<uint32_t> q;
    uint32_t owner, dir, depth, size, buf;
    std::atomic<unsigned> push, ok, again, perm, err, wake, nowait, skip_ts, skip_task;
    std::atomic<unsigned> commit, h5adv, h1adv, nd2_logged, commit_logged;
    std::atomic<unsigned long long> wake_log_ms;
    std::atomic<uint32_t> last_h5, last_h1;
};
static Cv2Q g_cv2q[CV2_MAXQ];
static std::atomic<int> g_cv2n{0};
static std::mutex g_cv2_mu;
static std::atomic<unsigned long long> g_cv2_flush_ms{0};
static std::atomic<unsigned> g_cv2_cloth_waits{0}, g_cv2_cloth_sigcommits{0}, g_cv2_cloth_siglog{0};
static std::atomic<uint32_t> g_cv2_cloth_sigword{0xFFFFFFFFu};

static Cv2Q* cv2_find(uint32_t q)
{
    const int n = g_cv2n.load(std::memory_order_acquire);
    for (int i = 0; i < n; i++) if (g_cv2q[i].q.load(std::memory_order_relaxed) == q) return &g_cv2q[i];
    return nullptr;
}
static Cv2Q* cv2_add(uint32_t q, uint32_t owner, uint32_t dir, uint32_t depth, uint32_t size, uint32_t buf)
{
    if (Cv2Q* e = cv2_find(q)) return e;
    std::lock_guard<std::mutex> g(g_cv2_mu);
    if (Cv2Q* e = cv2_find(q)) return e;
    const int n = g_cv2n.load(std::memory_order_relaxed);
    if (n >= CV2_MAXQ) return nullptr;
    Cv2Q* e = &g_cv2q[n];
    e->owner = owner; e->dir = dir; e->depth = depth; e->size = size; e->buf = buf;
    e->last_h5.store(r16(q + 0x08)); e->last_h1.store(r16(q + 0x00));
    e->q.store(q, std::memory_order_relaxed);
    g_cv2n.store(n + 1, std::memory_order_release);
    return e;
}
/* Resolve an eaSignal + waiter token the way hle_push does (read-only). */
static uint32_t cv2_resolve(uint32_t ea74, uint32_t hs, const char** how)
{
    if ((ea74 & 1u) && (hs >> 8) < 16) { *how = "spurs.wklInfo1[wid].arg"; return r32((ea74 & ~1u) + 0xB00u + (hs >> 8) * 0x20u + 0xCu); }
    if (ea74 & 1u) { *how = "spurs|1 but wid>=16 (raw eaSignal used)"; return ea74; }
    *how = "direct taskset"; return ea74;
}
static void cv2_dump_wkl(uint32_t spurs_or1)
{
    static uint32_t seen[8]; static int seen_n = 0;
    const uint32_t sp = spurs_or1 & ~1u;
    { std::lock_guard<std::mutex> g(g_cv2_mu);
      for (int i = 0; i < seen_n; i++) if (seen[i] == sp) return;
      if (seen_n < 8) seen[seen_n++] = sp; }
    for (uint32_t wid = 0; wid < 16; wid++) {
        const uint32_t a = r32(sp + 0xB00u + wid * 0x20u + 0xCu);
        if (a) fprintf(stderr, "[clothv2] wkl spurs=0x%08X wid=%u arg(taskset)=0x%08X%s\n", sp, wid, a, a == CV2_CLOTH_TS ? "  <== CLOTH taskset" : "");
    }
}
/* Item 8: PUT / PUTL issued by the cloth task (image 9000 or taskset 0x14C02A80).
 * Hash of the bytes written (LS source), per EA range, counted per second. */
#define CV2_MAXR 64
struct Cv2R { uint64_t ea; uint32_t size; unsigned long long hash; unsigned n, changed, same; };
static Cv2R g_cv2r[CV2_MAXR];
static int g_cv2rn = 0;
static unsigned g_cv2_put_sec = 0, g_cv2_put_total = 0, g_cv2_put_overflow = 0;
static std::mutex g_cv2r_mu;
static std::atomic<unsigned> g_cv2_cloth_seen{0};
static unsigned long long cv2_fnv(const uint8_t* ls, uint32_t lsa, uint32_t n)
{
    unsigned long long h = 1469598103934665603ull;
    for (uint32_t i = 0; i < n; i++) { h ^= ls[(lsa + i) & 0x3FFFFu]; h *= 1099511628211ull; }
    return h;
}
static void cv2_put_note(uint64_t ea, uint32_t size, unsigned long long h)
{
    g_cv2_put_sec++; g_cv2_put_total++;
    for (int i = 0; i < g_cv2rn; i++) if (g_cv2r[i].ea == ea && g_cv2r[i].size == size) {
        Cv2R& r = g_cv2r[i]; r.n++; if (r.hash == h) r.same++; else r.changed++; r.hash = h; return; }
    if (g_cv2rn < CV2_MAXR) { Cv2R& r = g_cv2r[g_cv2rn++]; r.ea = ea; r.size = size; r.hash = h; r.n = 1; r.changed = 1; r.same = 0; }
    else g_cv2_put_overflow++;
}
static void cv2_put_hook(int image_id, uint32_t cmd, uint32_t lsa, uint32_t eah, uint32_t eal, uint32_t size, const uint8_t* ls)
{
    if (!ls) return;
    const uint32_t ts = ((uint32_t)ls[0x27BC] << 24) | ((uint32_t)ls[0x27BD] << 16) | ((uint32_t)ls[0x27BE] << 8) | ls[0x27BF];
    if (image_id != 9000 && ts != CV2_CLOTH_TS) return;
    g_cv2_cloth_seen++;
    const uint32_t c = cmd & 0xFFu;
    const bool put = (c & 0xF8u) == 0x20u;          /* PUT/PUTB/PUTF (0x20-0x22), PUTL/PUTLB/PUTLF (0x24-0x26) */
    if (!put) return;
    std::lock_guard<std::mutex> g(g_cv2r_mu);
    if (c & 0x04u) {
        /* list: eal = LS address of the 8-byte elements {u32 stall|size, u32 eal}; size = list bytes. */
        uint32_t la = lsa & 0x3FFF0u;
        for (uint32_t o = 0; o + 8 <= size && o < 2048 * 8; o += 8) {
            const uint32_t el = (eal + o) & 0x3FFF8u;
            const uint32_t esz = (((uint32_t)ls[el] << 24) | ((uint32_t)ls[el + 1] << 16) | ((uint32_t)ls[el + 2] << 8) | ls[el + 3]) & 0x7FFFu;
            const uint32_t eea = ((uint32_t)ls[el + 4] << 24) | ((uint32_t)ls[el + 5] << 16) | ((uint32_t)ls[el + 6] << 8) | ls[el + 7];
            cv2_put_note(((uint64_t)eah << 32) | eea, esz, cv2_fnv(ls, la, esz));
            la = (la + esz + 15u) & 0x3FFF0u;
        }
    } else {
        cv2_put_note(((uint64_t)eah << 32) | eal, size, cv2_fnv(ls, lsa, size));
    }
}
static void cv2_put_flush()
{
    std::lock_guard<std::mutex> g(g_cv2r_mu);
    if (!g_cv2_put_sec)
        fprintf(stderr, "[clothv2] sec cloth-put total_this_sec=0 total=%u (NO PUT/PUTL from cloth this second; cloth MFC cmds seen=%u)\n",
                g_cv2_put_total, g_cv2_cloth_seen.exchange(0));
    else {
        fprintf(stderr, "[clothv2] sec cloth-put total_this_sec=%u total=%u ranges=%d overflow=%u cloth_mfc_cmds=%u\n",
                g_cv2_put_sec, g_cv2_put_total, g_cv2rn, g_cv2_put_overflow, g_cv2_cloth_seen.exchange(0));
        for (int i = 0; i < g_cv2rn; i++) {
            Cv2R& r = g_cv2r[i];
            if (!r.n) continue;
            fprintf(stderr, "[clothv2] sec cloth-put ea=0x%08X-0x%08X size=%u n=%u hash_changed=%u hash_same=%u hash=%016llX\n",
                    (uint32_t)r.ea, (uint32_t)r.ea + r.size, r.size, r.n, r.changed, r.same, r.hash);
            r.n = r.changed = r.same = 0;
        }
    }
    g_cv2_put_sec = 0;
}
static void cv2_tick()
{
    const unsigned long long now = cv2_ms();
    unsigned long long last = g_cv2_flush_ms.load(std::memory_order_relaxed);
    if (last && now - last < 1000) return;
    if (!g_cv2_flush_ms.compare_exchange_strong(last, now)) return;
    if (!last) return;
    const int n = g_cv2n.load(std::memory_order_acquire);
    for (int i = 0; i < n; i++) {
        Cv2Q& e = g_cv2q[i];
        const unsigned p = e.push.exchange(0), ok = e.ok.exchange(0), ag = e.again.exchange(0), pe = e.perm.exchange(0), er = e.err.exchange(0);
        const unsigned wk = e.wake.exchange(0), nw = e.nowait.exchange(0), sts = e.skip_ts.exchange(0), stk = e.skip_task.exchange(0);
        const unsigned cm = e.commit.exchange(0), h5a = e.h5adv.exchange(0), h1a = e.h1adv.exchange(0);
        if (!(p | wk | nw | sts | stk | cm)) continue;
        const uint32_t q = e.q.load();
        fprintf(stderr, "[clothv2] sec q=0x%08X dir=%u owner=0x%08X ppu_push=%u ok=%u again=%u perm=%u err=%u wake=%u nowaiter=%u skip_ts0=%u skip_task=%u spu_commit=%u spu_h5adv=%u spu_h1adv=%u | h1=%u h5=%u h8=%u p30=%04X p50=%04X\n",
                q, e.dir, e.owner, p, ok, ag, pe, er, wk, nw, sts, stk, cm, h5a, h1a,
                r16(q), r16(q + 8), r16(q + 0xE), r16(q + 0x30), r16(q + 0x50));
    }
    fprintf(stderr, "[clothv2] sec cloth ts=0x%08X signalled[0]=0x%08X bit31(task0)=%u waits=%u sigline_commits=%u\n",
            CV2_CLOTH_TS, r32(CV2_CLOTH_TS + CV2_CSTS_SIGNALLED), (r32(CV2_CLOTH_TS + CV2_CSTS_SIGNALLED) >> 31) & 1u,
            g_cv2_cloth_waits.exchange(0), g_cv2_cloth_sigcommits.exchange(0));
    cv2_put_flush();
}
/* Item 3: every init (uncapped). */
static void cv2_on_init(uint32_t owner, uint32_t q, uint32_t buf, uint32_t size, uint32_t depth, uint32_t dir, uint32_t rc)
{
    fprintf(stderr, "[clothv2] init q=0x%08X owner/eaSignal=0x%08X (%s) buf=0x%08X size=%u depth=%u dir=%u rc=0x%08X line70=%08X%08X\n",
            q, owner, (owner & 1u) ? "CellSpurs|1: taskset chosen per waiter wid" : "taskset", buf, size, depth, dir, rc,
            rc == 0 ? r32(q + 0x70) : 0u, rc == 0 ? r32(q + 0x74) : 0u);
    if (rc == 0) cv2_add(q, owner, dir, depth, size, buf);
    if (owner & 1u) cv2_dump_wkl(owner);
}
/* Item 3: attach (the stock HLE is a no-op returning CELL_OK; this wrapper is
 * registered ONLY when SPURS_CLOTHV2=1 and keeps that exact result). */
static void hle_attach_cv2(ppu_context* ctx)
{
    const uint32_t q = (uint32_t)ctx->gpr[3];
    static int _n = 0;
    if (_n < 8) { _n++; printf("[cellSpurs] LFQueueAttachLv2EventQueue(q=0x%08X)\n", q); }
    Cv2Q* e = q ? cv2_find(q) : nullptr;
    const uint32_t ea74 = (q && !(q & 127)) ? r32(q + 0x74) : 0u;
    fprintf(stderr, "[clothv2] attach q=0x%08X eaSignal=0x%08X dir=%u known=%u lr=0x%08X -> 0 (stock no-op)\n",
            q, ea74, e ? e->dir : 0xFFFFFFFFu, e ? 1u : 0u, (uint32_t)ctx->lr);
    if (ea74 & 1u) cv2_dump_wkl(ea74);
    ctx->gpr[3] = 0;
}
/* Items 1/6: a PushBody call that returned before the loop (null / align). */
static void cv2_on_push_early(uint32_t q, uint32_t src, uint32_t rc, uint32_t lr)
{
    fprintf(stderr, "[clothv2] push-early q=0x%08X src=0x%08X rc=0x%08X bailed=early(%s) lr=0x%08X\n",
            q, src, rc, rc == E_NULL ? "null" : "align", lr);
}
/* Items 1/6: every completed PushBody call. */
static void cv2_on_push_done(uint32_t q, uint32_t src, uint32_t blocking, uint32_t rc, uint32_t lr)
{
    Cv2Q* e = cv2_find(q);
    if (!e) e = cv2_add(q, r32(q + 0x74), r32(q + 0x24), r32(q + 0x14), r32(q + 0x10), r32(q + 0x1C) & ~1u);
    const uint32_t dir = r32(q + 0x24);
    if (e) {
        e->push++;
        if (rc == 0) e->ok++; else if (rc == E_AGAIN) e->again++; else if (rc == E_PERM) e->perm++; else e->err++;
    }
    if (dir != 2 && (!e || e->nd2_logged++ < 2000))
        fprintf(stderr, "[clothv2] push-dir!=2 q=0x%08X dir=%u rc=0x%08X bailed=%s src=0x%08X blk=%u eaSignal=0x%08X%08X lr=0x%08X\n",
                q, dir, rc, rc == E_PERM ? "YES(E_PERM, dir!=2 check, no slot written, no wake)" : "no",
                src, blocking, r32(q + 0x70), r32(q + 0x74), lr);
    cv2_tick();
}
/* Items 1/5/7: one wake attempt of the PPU push path. */
static void cv2_on_wake(uint32_t q, uint32_t pack, uint32_t idx, uint32_t hs, uint32_t ea70, uint32_t ea74,
                        uint32_t sig_ts, uint32_t sig_task, int called, uint32_t w_before, uint32_t w_after)
{
    Cv2Q* e = cv2_find(q);
    if (e) { if (called) e->wake++; else if (!sig_ts) e->skip_ts++; else e->skip_task++; }
    const bool cloth = (sig_ts == CV2_CLOTH_TS) || (e && e->dir != 2);
    const unsigned long long now = cv2_ms();
    bool log = cloth;
    if (!log && e) { unsigned long long l = e->wake_log_ms.load(); if (now - l >= 1000 && e->wake_log_ms.compare_exchange_strong(l, now)) log = true; }
    if (!e && !log) log = true;
    if (log) {
        const char* how = "?"; (void)cv2_resolve(ea74, hs, &how);
        const uint32_t mask = sig_task < 128 ? (0x80000000u >> (sig_task % 32u)) : 0u;
        fprintf(stderr, "[clothv2] wake q=0x%08X pack=%04X head=%u tail=%u idx=%u m_hs1[head]=0x%04X (BE) wid=%u task=%u eaSignal=0x%08X%08X resolved_ts=0x%08X via=%s%s signal_task(0x%08X,%u) %s sigword[%u] %08X->%08X mask=%08X(bit%u)\n",
                q, pack, (pack >> 10) & 0x1F, pack & 0x1F, idx, hs, hs >> 8, sig_task, ea70, ea74, sig_ts, how,
                sig_ts == CV2_CLOTH_TS ? " <== CLOTH" : "", sig_ts, sig_task,
                called ? "CALLED" : (!sig_ts ? "SKIPPED(sig_ts==0)" : "SKIPPED(task>=128)"),
                sig_task < 128 ? sig_task / 32u : 0u, w_before, w_after, mask, sig_task < 128 ? 31u - (sig_task % 32u) : 0u);
    }
    cv2_tick();
}
static void cv2_on_nowaiter(uint32_t q, uint32_t pack)
{
    Cv2Q* e = cv2_find(q);
    if (e) e->nowait++;
    static std::atomic<unsigned> n{0};
    if ((e && e->dir != 2) || n++ < 64)
        fprintf(stderr, "[clothv2] nowaiter q=0x%08X pack=%04X (%s)\n", q, pack, pack == 0xFFFF ? "pack=FFFF" : "head==tail");
}
/* Items 2/5: any task entering WAIT_SIGNAL (hook from spu_channels.c). */
static void cv2_wait_hook(uint32_t ts, uint32_t tid, uint32_t wobj, const uint8_t* ls)
{
    if (!ls) return;
    const bool cloth = (ts == CV2_CLOTH_TS);
    bool log = false;
    if (cloth) {
        const unsigned c = g_cv2_cloth_waits++;
        static std::atomic<unsigned> tot{0};
        const unsigned t = tot++;
        log = (t < 64) || (t % 500) == 0;
        (void)c;
    } else {
        static uint64_t seen[256]; static int seen_n = 0;
        const uint64_t k = ((uint64_t)ts << 32) | tid;
        std::lock_guard<std::mutex> g(g_cv2_mu);
        bool found = false;
        for (int i = 0; i < seen_n; i++) if (seen[i] == k) { found = true; break; }
        if (!found && seen_n < 256) { seen[seen_n++] = k; log = true; }
    }
    if (log) {
        auto L32 = [&](uint32_t a) { return ((uint32_t)ls[a] << 24) | ((uint32_t)ls[a + 1] << 16) | ((uint32_t)ls[a + 2] << 8) | ls[a + 3]; };
        const uint32_t wid = L32(0x1DC), wid8 = L32(0x1D8);
        const uint32_t tok = ((wid & 0xFFu) << 8) | (tid & 0xFFu);
        fprintf(stderr, "[clothv2] wait ts=0x%08X task=%u%s LS27D4=%02X %02X %02X %02X LS27BC=0x%08X LS1D8=0x%08X LS1DC(wid)=0x%08X token_expected=0x%04X wobj=0x%08X sig[0..3]=%08X %08X %08X %08X\n",
                ts, tid, cloth ? " <== CLOTH" : "", ls[0x27D4], ls[0x27D5], ls[0x27D6], ls[0x27D7], L32(0x27BC), wid8, wid, tok, wobj,
                r32(ts + 0x40), r32(ts + 0x44), r32(ts + 0x48), r32(ts + 0x4C));
        /* Which queue line holds this task's waiter token (active push2 / pop2 ring only). */
        int hits = 0;
        const int n = g_cv2n.load(std::memory_order_acquire);
        for (int i = 0; i < n; i++) {
            const uint32_t q = g_cv2q[i].q.load();
            for (int ring = 0; ring < 2; ring++) {
                const uint32_t base = ring ? 0x50u : 0x30u;
                const uint32_t pack = r16(q + base);
                if (pack == 0xFFFF) continue;
                uint32_t h = (pack >> 10) & 0x1F; const uint32_t tl = pack & 0x1F;
                for (int s = 0; s < 30 && h != tl; s++) {
                    const uint32_t idx = h >= 15 ? h - 15 : h;
                    const uint32_t hs = r16(q + base + 2 + 2 * idx);
                    if ((hs & 0xFFu) == (tid & 0xFFu)) {
                        const char* how = "?";
                        const uint32_t rts = cv2_resolve(r32(q + 0x74), hs, &how);
                        fprintf(stderr, "[clothv2] wait   waiter-in q=0x%08X dir=%u ring=%s pack=%04X idx=%u hs=0x%04X (wid=%u task=%u)%s eaSignal=0x%08X -> would signal ts=0x%08X via %s%s\n",
                                q, g_cv2q[i].dir, ring ? "pop2" : "push2", pack, idx, hs, hs >> 8, hs & 0xFF,
                                hs == tok ? "" : " TOKEN!=expected", r32(q + 0x74), rts, how, rts == ts ? " (== waiter ts)" : " (!= waiter ts)");
                        hits++;
                    }
                    h = (h + 1 >= 30) ? 0 : h + 1;
                }
            }
        }
        if (!hits) fprintf(stderr, "[clothv2] wait   waiter-in none (%d queues scanned)\n", n);
        if (cloth) {
            const uint32_t qs[2] = {0x14C02900u, 0x14C02980u};
            for (uint32_t q : qs)
                fprintf(stderr, "[clothv2] wait   cloth-q 0x%08X h1=%u h4=%u h5=%u h8=%u dir=%u depth=%u p30=%04X hs1=%04X %04X %04X p50=%04X hs2=%04X %04X %04X eaSignal=0x%08X%08X\n",
                        q, r16(q), r16(q + 6), r16(q + 8), r16(q + 0xE), r32(q + 0x24), r32(q + 0x14),
                        r16(q + 0x30), r16(q + 0x32), r16(q + 0x34), r16(q + 0x36),
                        r16(q + 0x50), r16(q + 0x52), r16(q + 0x54), r16(q + 0x56), r32(q + 0x70), r32(q + 0x74));
        }
    }
    cv2_tick();
}
/* SPU-side pushes / pops / signals (lock-line commits; hook from spu_channels.c). */
static void cv2_line_hook(uint32_t line)
{
    if (line == (CV2_CLOTH_TS & ~127u)) {
        g_cv2_cloth_sigcommits++;
        const uint32_t w = r32(CV2_CLOTH_TS + CV2_CSTS_SIGNALLED);
        const uint32_t o = g_cv2_cloth_sigword.exchange(w);
        if (o != w && g_cv2_cloth_siglog++ < 400)
            fprintf(stderr, "[clothv2] cloth-sigline commit signalled[0] %08X->%08X bit31(task0)=%u\n", o, w, (w >> 31) & 1u);
    }
    Cv2Q* e = cv2_find(line);
    if (e) {
        e->commit++;
        const uint32_t h5 = r16(line + 8), h1 = r16(line);
        const uint32_t o5 = e->last_h5.exchange(h5), o1 = e->last_h1.exchange(h1);
        if (o5 != h5) e->h5adv++;
        if (o1 != h1) e->h1adv++;
        if (e->dir != 2 && e->commit_logged++ < 400)
            fprintf(stderr, "[clothv2] spu-commit q=0x%08X dir=%u h1=%u h4=%u h5=%u h8=%u p30=%04X hs1[0..2]=%04X %04X %04X p50=%04X hs2[0..2]=%04X %04X %04X\n",
                    line, e->dir, h1, r16(line + 6), h5, r16(line + 0xE), r16(line + 0x30), r16(line + 0x32), r16(line + 0x34), r16(line + 0x36),
                    r16(line + 0x50), r16(line + 0x52), r16(line + 0x54), r16(line + 0x56));
    }
    cv2_tick();
}
/* ---- end SPURS_CLOTHV2 ---- */

static void hle_init(ppu_context* ctx)
{
    const uint32_t owner = (uint32_t)ctx->gpr[3], q = (uint32_t)ctx->gpr[4], buf = (uint32_t)ctx->gpr[5];
    const uint32_t size = (uint32_t)ctx->gpr[6], depth = (uint32_t)ctx->gpr[7], dir = (uint32_t)ctx->gpr[8];
    uint32_t rc = 0;
    if (!q || (size && !buf)) rc = E_NULL;
    else if ((size && (size > 0x4000 || (size & 15))) || !depth || depth > 0x7fff || dir > 3) rc = E_INVAL;
    else if ((q & 127) || (buf & 15)) rc = E_ALIGN;
    else {
        spu_lockline_lock();
        const uint32_t init = r32(q + 0x2C);
        if (init == 2) {
            if (r32(q + 0x10) != size || r32(q + 0x14) != depth || r32(q + 0x1C) != buf) rc = E_INVAL;
        } else if (init != 0) {
            rc = E_STAT;
        } else {
            memset(P(q), 0, 128);
            w32(q + 0x10, size);
            w32(q + 0x14, depth);
            w64(q + 0x18, (uint64_t)buf | (dir == 3 ? 1u : 0u));
            w32(q + 0x20, 0xFFFFFFFFu);              /* bs[4] = -1 */
            w32(q + 0x24, dir);
            w32(q + 0x28, dir == 3 ? 0xFFFFFFFFu : 0u); /* v1 */
            if (dir == 3) { w16(q + 0x30, 0xFFFF); w16(q + 0x50, 0xFFFF); }
            w64(q + 0x70, (uint64_t)owner);          /* eaSignal = taskset */
        }
        spu_coh_notify_write(q);
        spu_lockline_unlock();
    }
    if (sf_lfq_max() >= 0 && rc == 0) sf_lfq_spu_register(q, owner, depth, dir, sf_lfq_max());   /* [sf-blackhang] log-only */
    if (sf_lfq_max() >= 0) fprintf(stderr, "[sf-lc] lfq_init q=0x%08X owner=0x%08X buf=0x%08X size=%u depth=%u dir=%u rc=0x%08X\n", q, owner, buf, size, depth, dir, rc);   /* [sf-blackhang] log-only */
    if (sf_lfq_cap(g_init_n++, 16))
        fprintf(stderr, "[sf-lfq] init owner=0x%08X q=0x%08X buf=0x%08X size=%u depth=%u dir=%u -> 0x%08X\n",
                owner, q, buf, size, depth, dir, rc);
    if (cv2_on()) cv2_on_init(owner, q, buf, size, depth, dir, rc);   /* SPURS_CLOTHV2 log-only */
    ctx->gpr[3] = rc;
}

static void hle_push(ppu_context* ctx)
{
    const uint32_t q = (uint32_t)ctx->gpr[3], src = (uint32_t)ctx->gpr[4], blocking = (uint32_t)ctx->gpr[5];
    uint32_t rc = 0, slot = 0, dest = 0, h1 = 0, h8 = 0, sig_ts = 0, sig_task = 0xFFFFFFFFu;
    uint32_t cv_pack = 0xFFFFFFFFu, cv_idx = 0, cv_hs = 0xFFFFFFFFu, cv_ea70 = 0, cv_ea74 = 0; int cv_waiter = 0;   /* SPURS_CLOTHV2 log-only */
    if (!q || !src) { if (cv2_on()) cv2_on_push_early(q, src, E_NULL, (uint32_t)ctx->lr); ctx->gpr[3] = E_NULL; return; }
    if (q & 127) { if (cv2_on()) cv2_on_push_early(q, src, E_ALIGN, (uint32_t)ctx->lr); ctx->gpr[3] = E_ALIGN; return; }
    for (unsigned spins = 0;; spins++) {
        {
            std::lock_guard<std::mutex> g(g_push_mu);
            spu_lockline_lock();
            const uint32_t d_pack_before = r16(q + 0x30);   /* SF_DIAG only */
            const uint32_t dir = r32(q + 0x24), size = r32(q + 0x10), depth = r32(q + 0x14);
            const uint32_t buf = r32(q + 0x1C) & ~1u, ring = 2 * depth;
            if (dir != 2) rc = E_PERM;
            else if (!depth || !size) rc = E_STAT;
            else {
                h1 = r16(q + 0x00); h8 = r16(q + 0x0E);
                uint32_t used = (h8 + ring - h1) % ring;
                if (used >= depth) rc = E_AGAIN;
                else {
                    slot = h8;
                    dest = buf + size * (slot >= depth ? slot - depth : slot);
                    memcpy(P(dest), P(src), size);
                    std::atomic_thread_fence(std::memory_order_seq_cst);
                    const uint16_t next = (uint16_t)(slot + 1 >= ring ? 0 : slot + 1);
                    w16(q + 0x0E, next);   /* push1.m_h8: reserved */
                    w16(q + 0x08, next);   /* push1.m_h5: completed */
                    rc = 0;
                    /* Wake a parked SPU consumer, as the SDK's CompletePushPointer
                     * does: push2.pack (q+0x30) holds a 5-bit waiter ring
                     * (head bits 10..14, tail bits 0..4) and m_hs1[15] (q+0x32)
                     * the waiting task ids; signal eaSignal(q+0x70) task m_hs1[head].
                     * PS3SPUMOC's three tasks park in WAIT_SIGNAL on their queue and
                     * the main thread spins until they consume -> black screen. */
                    {
                        const uint16_t pack = r16(q + 0x30);
                        cv_pack = pack;   /* SPURS_CLOTHV2 log-only copy */
                        const uint32_t head = (pack >> 10) & 0x1F, tail = pack & 0x1F;
                        if (pack != 0xFFFF && head != tail) {
                            const uint32_t idx = head >= 15 ? head - 15 : head;
                            /* m_hs1 entry = (workload id << 8) | task id, as the SPU task library records it
                             * (needs the per-taskset wid from CreateTaskset). eaSignal is the taskset, or the
                             * CellSpurs instance with bit 0 set: then the taskset is wklInfo1[wid].arg
                             * (CellSpurs + 0xB00 + wid*0x20 + 8, low word at +0xC). */
                            const uint16_t hs = r16(q + 0x32 + 2 * idx);
                            sig_task = hs & 0xFFu;
                            sig_ts = r32(q + 0x74);
                            if ((sig_ts & 1u) && (hs >> 8) < 16) sig_ts = r32((sig_ts & ~1u) + 0xB00u + (uint32_t)(hs >> 8) * 0x20u + 0xCu);
                            if (cv2_on()) { cv_idx = idx; cv_hs = hs; cv_waiter = 1; cv_ea70 = r32(q + 0x70); cv_ea74 = r32(q + 0x74); }   /* SPURS_CLOTHV2 log-only copy */
                            const uint16_t nh = (uint16_t)(head == 0x1D ? 0 : (head + 1) << 10);
                            w16(q + 0x30, (uint16_t)((pack & 0x83FF) | nh));
                        }
                    }
                }
            }
            /* notify under the lock-line lock: the watcher list is walked unlocked otherwise (crash in play46/48) */
            if (rc == 0) { spu_coh_notify_write(dest); spu_coh_notify_write(q); }
            spu_lockline_unlock();
            sf_diag::on_push(q, rc, d_pack_before, r16(q + 0x30), sig_task, (uint32_t)ctx->lr);
            if (rc == 0 && sig_ts && sig_task < 128) { const uint32_t cv_w = cv2_on() ? r32(sig_ts + 0x40u + (sig_task / 32u) * 4u) : 0u; spu_taskset_signal_task(sig_ts, sig_task); static unsigned sn = 0; if (sf_lfq_cap(sn++, 16)) fprintf(stderr, "[sf-lfq] push q=0x%08X woke SPU consumer task %u (taskset 0x%08X)\n", q, sig_task, sig_ts); if (cv2_on()) cv2_on_wake(q, cv_pack, cv_idx, cv_hs, cv_ea70, cv_ea74, sig_ts, sig_task, 1, cv_w, r32(sig_ts + 0x40u + (sig_task / 32u) * 4u)); }
            else if (rc == 0 && cv2_on()) { if (cv_waiter) cv2_on_wake(q, cv_pack, cv_idx, cv_hs, cv_ea70, cv_ea74, sig_ts, sig_task, 0, 0u, 0u); else cv2_on_nowaiter(q, cv_pack); }   /* SPURS_CLOTHV2 log-only */
        }
        if (rc == E_AGAIN && blocking) {
            if (g_full_n++ < 4) fprintf(stderr, "[sf-lfq] push q=0x%08X full, blocking wait\n", q);
            std::this_thread::sleep_for(std::chrono::microseconds(spins < 64 ? 0 : 200));
            continue;
        }
        break;
    }
    if (r32(q + 0x14) <= 8) {   /* small (MOC) queues: log every push, uncapped up to 400 */
        static std::atomic<unsigned> mn{0};
        const bool sf_ok = sf_lfq_cap(mn++, 400);
        if (sf_ok)
            fprintf(stderr, "[sf-lfq2] push q=0x%08X blk=%u rc=0x%08X h1=%u h4=%u h5=%u h8=%u p30=%04X p50=%04X hs1[0..2]=%04X %04X %04X lr=0x%08X\n",
                    q, blocking, rc, r16(q), r16(q + 6), r16(q + 8), r16(q + 0xE), r16(q + 0x30), r16(q + 0x50),
                    r16(q + 0x32), r16(q + 0x34), r16(q + 0x36), (uint32_t)ctx->lr);
        if (sf_ok) fprintf(stderr, "[sf-lfq2]   payload src=0x%08X: %08X %08X %08X %08X\n", src, r32(src), r32(src + 4), r32(src + 8), r32(src + 12));
    }
    { static std::atomic<unsigned> sf_lcp{0};   /* [sf-blackhang] log-only */
      if (sf_lfq_max() >= 0 && rc == 0 && sf_lfq_cap(sf_lcp++, 0x7fffffffu))
          fprintf(stderr, "[sf-lc] lfq_push q=0x%08X slot=%u h1=%u blk=%u via=ppu lr=0x%08X\n", q, slot, h1, blocking, (uint32_t)ctx->lr); }
    if (sf_lfq_cap(g_push_n++, 24))
        fprintf(stderr, "[sf-lfq] push#%u q=0x%08X src=0x%08X blk=%u h1=%u slot=%u dest=0x%08X -> 0x%08X\n",
                (unsigned)g_push_n.load(), q, src, blocking, h1, slot, dest, rc);
    if (cv2_on()) cv2_on_push_done(q, src, blocking, rc, (uint32_t)ctx->lr);   /* SPURS_CLOTHV2 log-only */
    ctx->gpr[3] = rc;
}
/* cellSyncLFQueueSize (NID 0x167EA63E) on the public layout. The SDK's
 * libsync version reads a host-layout struct (a little-endian "count" at +8,
 * i.e. push1.m_h5/m_h6 byte-swapped), so for any queue that has ever been
 * pushed to it returns a huge non-zero size. The game's drain loop
 * (func_00543DA4: yield until Size(q+0x30)+Size(q+0x34)==0) then spins
 * forever while audio keeps running: hang-1532, black screen.
 * size = push1.m_h5 (completed pushes) - pop1.m_h1 (completed pops), modulo
 * the 2*depth ring the counters run over. Read under the lock-line lock so
 * the pair is consistent. */
static void hle_size(ppu_context* ctx)
{
    const uint32_t q = (uint32_t)ctx->gpr[3], out = (uint32_t)ctx->gpr[4];
    if (!q || !out) { ctx->gpr[3] = E_NULL; return; }
    if (q & 127) { ctx->gpr[3] = E_ALIGN; return; }
    spu_lockline_lock();
    const uint32_t h1 = r16(q + 0x00), h5 = r16(q + 0x08), depth = r32(q + 0x14);
    spu_lockline_unlock();
    const uint32_t ring = 2 * depth;
    const uint32_t size = (h1 <= h5) ? h5 - h1 : h5 + ring - h1;
    w32(out, size);
    sf_diag::on_size(q, size);
    static std::atomic<unsigned> n{0};
    if (n++ < 8) fprintf(stderr, "[sf-lfq] size q=0x%08X h1=%u h5=%u depth=%u -> %u\n", q, h1, h5, depth, size);
    ctx->gpr[3] = 0;
}
} /* namespace sf_lfq */


static void sf_register_lfqueue_overrides(void)
{
    ps3_hle_register_ctx(0x011EE38Bu, "_cellSpursLFQueueInitialize[sf-port]", sf_lfq::hle_init);
    ps3_hle_register_ctx(0x8A85674Du, "_cellSpursLFQueuePushBody[sf-port]", sf_lfq::hle_push);
    ps3_hle_register_ctx(0x167EA63Eu, "cellSyncLFQueueSize[sf-port]", sf_lfq::hle_size);
    sf_diag::start();
    if (sf_lfq::cv2_on()) {   /* SPURS_CLOTHV2=1 only: log-only hooks; nothing registered when unset */
        ps3_hle_register_ctx(0x1656D49Fu, "cellSpursLFQueueAttachLv2EventQueue[sf-clothv2]", sf_lfq::hle_attach_cv2);
        g_sf_clothv2_wait_hook = sf_lfq::cv2_wait_hook;
        g_sf_clothv2_line_hook = sf_lfq::cv2_line_hook;
        g_sf_clothv2_put_hook = sf_lfq::cv2_put_hook;
        fprintf(stderr, "[clothv2] SPURS_CLOTHV2=1: log-only hooks on (init/push/attach/wait/line-commit)\n");
    }
    fprintf(stderr, "[sf-lfq] port overrides registered (init 0x011EE38B, push 0x8A85674D)\n");
}
