/* ---------------------------------------------------------------------------
 * SF_DIAG=1: DIAGNOSE-ONLY watcher for freeze-1555 (snow battle). It reads
 * guest memory and counts calls; it never writes guest memory and changes no
 * return value. Unset, nothing runs (one bool test in Size/PushBody).
 * Watches the render-slot object (state at slot+0x18, idx at obj+0x298),
 * the taskset 0x16FA2000 queues (h1/h5, h4/h8, push2) and its signalled word,
 * and prints a status line every 2 s plus the last 256 events once the slot
 * states stop changing for 5 s. Addresses default to the freeze-1555 dumps;
 * override with SF_DIAG_OBJ / _Q / _Q2 / _Q3 / _TS (hex).
 * -----------------------------------------------------------------------*/
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <process.h>
#include <windows.h>
extern "C" volatile unsigned g_spu_putllc_count;
namespace sf_diag {
static bool on = false;
static uint32_t W_OBJ = 0x16ECF950u, W_Q = 0x16FA3900u, W_Q2 = 0x16FA3980u, W_Q3 = 0x16FA3A00u, W_TS = 0x16FA2000u;
struct Ev { uint64_t t; uint32_t what, a, b, c; };
static Ev ring[2048];
static std::atomic<uint32_t> rpos{0};
static std::atomic<unsigned long long> size_calls{0}, size_nz{0}, push_ok{0}, push_again{0}, push_other{0}, push_wq{0};
static inline uint64_t now_ms() { return (uint64_t)std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
static bool committed(uint32_t ea, uint32_t n) {
    MEMORY_BASIC_INFORMATION mi;
    for (uint32_t p = ea & ~0xFFFu; p < ea + n; p += 0x1000) {
        if (!VirtualQuery(vm_base + p, &mi, sizeof mi) || mi.State != MEM_COMMIT || (mi.Protect & (PAGE_NOACCESS | PAGE_GUARD))) return false;
    }
    return true;
}
static inline uint32_t g16(uint32_t ea) { const uint8_t* p = vm_base + ea; return (uint32_t)((p[0] << 8) | p[1]); }
static inline uint32_t g32(uint32_t ea) { const uint8_t* p = vm_base + ea; return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | p[3]; }
static void ev(uint32_t w, uint32_t a, uint32_t b, uint32_t c) {
    uint32_t i = rpos.fetch_add(1) & 2047; ring[i].t = now_ms(); ring[i].what = w; ring[i].a = a; ring[i].b = b; ring[i].c = c;
}
static const char* wname(uint32_t w) {
    switch (w) { case 1: return "slot.state"; case 2: return "idx"; case 3: return "q.h1h5"; case 4: return "q.push2";
                 case 5: return "ts.signalled"; case 6: return "push"; case 7: return "size!=0"; case 8: return "q.h4h8"; default: return "?"; }
}
static void dump_ring(FILE* f, unsigned n) {
    const uint32_t e = rpos.load(), s = e > n ? e - n : 0;
    for (uint32_t k = s; k < e; k++) { const Ev& v = ring[k & 2047];
        fprintf(f, "[sfdiag-ev] #%u t=%llu %s a=0x%08X b=0x%08X c=0x%08X\n", k, (unsigned long long)v.t, wname(v.what), v.a, v.b, v.c); }
}
static uint32_t envhex(const char* n, uint32_t d) { const char* e = getenv(n); return (e && *e) ? (uint32_t)strtoul(e, 0, 16) : d; }
static void watcher() {
    uint32_t last[16] = {0}; bool init = false; bool dumped = false; unsigned long long slot_changes = 0;
    uint64_t t_last_slot = now_ms(), t_status = now_ms(); unsigned putllc_prev = g_spu_putllc_count;
    for (;;) {
        std::this_thread::sleep_for(std::chrono::microseconds(500));
        const uint64_t t = now_ms();
        if (!committed(W_OBJ, 0x2A0) || !committed(W_Q, 0x80) || !committed(W_Q2, 0x80) || !committed(W_Q3, 0x80) || !committed(W_TS, 0x80)) {
            if (t - t_status >= 2000) { fprintf(stderr, "[sfdiag] t=%llu watched pages not committed yet\n", (unsigned long long)t); t_status = t; }
            continue;
        }
        const uint32_t arr = g32(W_OBJ + 0x290), idx = g32(W_OBJ + 0x298), cnt = g32(W_OBJ + 0x294);
        const bool arr_ok = arr && arr < 0x30000000u && cnt >= 1 && cnt <= 4 && committed(arr, 0xC0);
        uint32_t cur[16] = {0};
        cur[0] = arr_ok ? g32(arr + 0x18) : 0xFFFFFFFFu;
        cur[1] = (arr_ok && cnt >= 2) ? g32(arr + 0x60 + 0x18) : 0xFFFFFFFFu;
        cur[2] = idx;
        cur[3] = (g16(W_Q) << 16) | g16(W_Q + 8);   cur[4] = g16(W_Q + 0x30);  cur[5] = g32(W_TS + 0x40);
        cur[6] = (g16(W_Q2) << 16) | g16(W_Q2 + 8); cur[7] = g16(W_Q2 + 0x30);
        cur[8] = (g16(W_Q3) << 16) | g16(W_Q3 + 8); cur[9] = g16(W_Q3 + 0x30);
        cur[10] = (g16(W_Q + 6) << 16) | g16(W_Q + 0xE);
        if (!init) { memcpy(last, cur, sizeof cur); init = true; }
        if (cur[0] != last[0]) { ev(1, arr, last[0], cur[0]); t_last_slot = t; slot_changes++; dumped = false; }
        if (cur[1] != last[1]) { ev(1, arr + 0x60, last[1], cur[1]); t_last_slot = t; slot_changes++; dumped = false; }
        if (cur[2] != last[2]) ev(2, W_OBJ, last[2], cur[2]);
        if (cur[3] != last[3]) ev(3, W_Q, last[3], cur[3]);
        if (cur[4] != last[4]) ev(4, W_Q, last[4], cur[4]);
        if (cur[5] != last[5]) ev(5, W_TS, last[5], cur[5]);
        if (cur[6] != last[6]) ev(3, W_Q2, last[6], cur[6]);
        if (cur[7] != last[7]) ev(4, W_Q2, last[7], cur[7]);
        if (cur[8] != last[8]) ev(3, W_Q3, last[8], cur[8]);
        if (cur[9] != last[9]) ev(4, W_Q3, last[9], cur[9]);
        if (cur[10] != last[10]) ev(8, W_Q, last[10], cur[10]);
        memcpy(last, cur, sizeof cur);
        if (t - t_status >= 2000) {
            const unsigned pl = g_spu_putllc_count;
            fprintf(stderr, "[sfdiag] t=%llu slot0=%u slot1=%u idx=%u slotchg=%llu q3900 h1h5=%08X h4h8=%08X p30=%04X q3980 h1h5=%08X p30=%04X q3A00 h1h5=%08X p30=%04X ts.sig=%08X putllc/2s=%u size_calls=%llu size_nz=%llu push_wq=%llu push_ok=%llu push_again=%llu push_other=%llu ev=%u\n",
                    (unsigned long long)t, cur[0], cur[1], cur[2], slot_changes, cur[3], cur[10], cur[4], cur[6], cur[7], cur[8], cur[9], cur[5],
                    pl - putllc_prev, size_calls.load(), size_nz.load(), push_wq.load(), push_ok.load(), push_again.load(), push_other.load(), rpos.load());
            putllc_prev = pl; t_status = t;
        }
        if (!dumped && slot_changes > 0 && t - t_last_slot >= 5000) {
            dumped = true;
            fprintf(stderr, "[sfdiag] STALL: slot states unchanged for %llu ms; last 256 events:\n", (unsigned long long)(t - t_last_slot));
            dump_ring(stderr, 256);
            char fn[64]; snprintf(fn, sizeof fn, "sf_diag_stall_%d.txt", _getpid());
            FILE* f = fopen(fn, "w"); if (f) { dump_ring(f, 2048); fclose(f); }
            fflush(stderr);
        }
    }
}
static void start() {
    const char* e = getenv("SF_DIAG"); if (!e || !*e || *e == '0') return;
    W_OBJ = envhex("SF_DIAG_OBJ", W_OBJ); W_Q = envhex("SF_DIAG_Q", W_Q); W_Q2 = envhex("SF_DIAG_Q2", W_Q2);
    W_Q3 = envhex("SF_DIAG_Q3", W_Q3); W_TS = envhex("SF_DIAG_TS", W_TS);
    on = true;
    fprintf(stderr, "[sfdiag] on: obj=0x%08X q=0x%08X q2=0x%08X q3=0x%08X ts=0x%08X (read-only watcher)\n", W_OBJ, W_Q, W_Q2, W_Q3, W_TS);
    std::thread(watcher).detach();
}
static inline void on_size(uint32_t q, uint32_t size) { if (!on) return; size_calls++; if (size) { size_nz++; ev(7, q, size, 0); } }
static inline void on_push(uint32_t q, uint32_t rc, uint32_t pack_before, uint32_t pack_after, uint32_t sig_task, uint32_t lr) {
    if (!on) return;
    if (rc == 0) push_ok++; else if (rc == 0x80410901u) push_again++; else push_other++;
    if (q == W_Q || q == W_Q3) { push_wq++; ev(6, q, rc, (pack_before << 16) | pack_after); ev(6, q, (g16(q) << 16) | g16(q + 8), (sig_task << 24) | (lr & 0xFFFFFFu)); }
}
} /* namespace sf_diag */
