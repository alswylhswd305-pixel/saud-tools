/* ---------------------------------------------------------------------------------------------------------------
 * saud_tail_catcher.c -- "Empty-Tail Catcher" (Saud's name: sayd al-dhayl al-farigh), SW3Z BLJM60313 side build only.
 * T-135, 2026-12-04. Own code, clean-room (no RPCS3/GPL code).
 *
 * What it is for: the 20:56 SW3Z hang dump shows the game's main loop spinning in guest func_004F6ABC. That function
 * flushes the current slot of a 96-byte slot ring (object +0x290 base, +0x294 count, +0x298 current index; slot +0x18
 * state). It yields (syscall 0x2B, sys_ppu_thread_yield) while slot.state == 1, then writes 3, calls func_005172A0
 * and writes 0. func_004F72D8 (open next slot) has the same wait. The PPU code around it only ever writes 0, 1 and 3
 * to that field, so the state==1 -> other transition is made by someone else (an SPU task / DMA, by elimination).
 *
 * Detection: a watcher thread polls cellGcm_flip_request_count() every 250 ms; "stall" = no new flip for 8 s
 * (SAUD_TAILCATCH_STALL_MS). The two patched wait loops (side copy of ppu_recomp_002.cpp only) call
 * saud_tail_catcher_spin() on every yield, so the watcher knows exactly which slot the game is spinning on.
 *
 * Interventions (each has its own off switch; everything off: SAUD_WATCHDOG_OFF=1):
 *   a) NUDGE   (SAUD_TAILCATCH_NUDGE_OFF=1): when the stall is >= 8 s AND the game has spun on the same slot for
 *              >= 8 s, the spinning thread itself (never another thread) leaves the wait as if the slot had been
 *              released, then runs the game's own code (state 3, func_005172A0, state 0). Max SAUD_TAILCATCH_MAX (8).
 *   b) SPU     (SAUD_TAILCATCH_SPU_OFF=1): report only. Moving a running SPU program from the interpreter to lifted
 *              code is not possible at run time (no lifted code exists for the interpreted path), and restarting it
 *              would throw away its local store and DMA state. The log says so when a stall is seen.
 *   c) PRESENT (SAUD_TAILCATCH_PRESENT_OFF=1): report only. Re-presenting the last image from this thread would touch
 *              the D3D12 backend off its own thread and would not advance the game (no new guest frame exists).
 * Nothing kills or restarts guest threads.
 * Log: SAUD_TAILCATCH_LOG_DIR\watchdog_<yyyyMMdd-HHmmss>.txt (default: current dir).
 * -------------------------------------------------------------------------------------------------------------*/
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <stdarg.h>
#ifdef _WIN32
#include <windows.h>
#include "sys_ppu_thread.h"

extern uint32_t cellGcm_flip_request_count(void);   /* runtime_layer cellGcmSys.obj */
extern uint32_t vm_read32(uint64_t addr);            /* runtime, big-endian guest load */

static int  s_on, s_nudge_on, s_spu_on, s_present_on;
static long s_stall_ms = 8000, s_max_nudge = 8;
static FILE* s_log;
static CRITICAL_SECTION s_lock;
static ULONGLONG s_t0;

/* spin record, written by the spinning guest thread, read by the watcher */
static volatile LONG     g_spin_site, g_spin_slot, g_spin_obj, g_spin_state;
static volatile LONG64   g_spin_start, g_spin_last, g_spin_iters;
static volatile LONG     g_spin_host_tid, g_spin_guest_tid;
static volatile LONG     g_force_slot;             /* watcher -> spinner: leave the wait on this slot */
static volatile LONG     g_nudges;

static void logf_(const char* fmt, ...)
{
    if (!s_log) return;
    SYSTEMTIME st; GetLocalTime(&st);
    char buf[2048];
    va_list ap; va_start(ap, fmt); vsnprintf(buf, sizeof buf, fmt, ap); va_end(ap);
    EnterCriticalSection(&s_lock);
    fprintf(s_log, "%02d:%02d:%02d.%03d t=%7.3fs  %s\n", st.wHour, st.wMinute, st.wSecond, st.wMilliseconds,
            (double)(GetTickCount64() - s_t0) / 1000.0, buf);
    fflush(s_log);
    LeaveCriticalSection(&s_lock);
    fprintf(stderr, "[tail-catcher] %s\n", buf);
}

static const char* thread_name_by_host(DWORD htid, char out[65])
{
    out[0] = 0;
    for (int i = 0; i < PPU_THREAD_MAX; i++) {
        volatile ppu_thread_info* t = &g_ppu_threads[i];
        if (t->state == PPU_THREAD_STATE_FREE) continue;
        if (t->host_tid == htid) { memcpy(out, (const void*)t->name, 64); out[64] = 0; return out; }
    }
    snprintf(out, 65, "%s", htid == (DWORD)GetCurrentThreadId() ? "?" : "(no guest record: main thread?)");
    return out;
}

/* Called from the patched wait loops (side copy of ppu_recomp_002.cpp) on every yield. Returns 1 = leave the wait. */
int saud_tail_catcher_spin(uint32_t site, uint32_t slot, uint32_t obj, uint32_t state, uint64_t guest_tid)
{
    if (!s_on) return 0;
    static __declspec(thread) ULONGLONG tl_last;
    static __declspec(thread) uint32_t  tl_slot;
    const ULONGLONG now = GetTickCount64();
    if (tl_slot != slot || now - tl_last > 200) {          /* a new spin episode */
        tl_slot = slot;
        InterlockedExchange64(&g_spin_start, (LONG64)now);
        InterlockedExchange64(&g_spin_iters, 0);
        InterlockedExchange(&g_spin_site, (LONG)site);
        InterlockedExchange(&g_spin_slot, (LONG)slot);
        InterlockedExchange(&g_spin_obj, (LONG)obj);
        InterlockedExchange(&g_spin_host_tid, (LONG)GetCurrentThreadId());
        InterlockedExchange(&g_spin_guest_tid, (LONG)guest_tid);
    }
    tl_last = now;
    InterlockedExchange(&g_spin_state, (LONG)state);
    InterlockedExchange64(&g_spin_last, (LONG64)now);
    InterlockedIncrement64(&g_spin_iters);
    if (s_nudge_on && (uint32_t)g_force_slot == slot && slot != 0) {
        InterlockedExchange(&g_force_slot, 0);
        logf_("NUDGE APPLIED (a): host tid %lu guest tid %llu left the wait in %s on slot 0x%08X (state was %u, "
              "spun %.1f s, %lld yields); the game's own code now writes state 3, runs func_005172A0, writes 0",
              GetCurrentThreadId(), (unsigned long long)guest_tid, site == 0x004F6ABC ? "func_004F6ABC" : "func_004F72D8",
              slot, state, (double)(now - (ULONGLONG)g_spin_start) / 1000.0, (long long)g_spin_iters);
        tl_slot = 0;
        return 1;
    }
    return 0;
}

static void dump_ring(uint32_t obj, uint32_t slot)
{
    const uint32_t base = vm_read32(obj + 0x290), cnt = vm_read32(obj + 0x294), idx = vm_read32(obj + 0x298);
    logf_("DIAG object 0x%08X: ring base 0x%08X count %u current index %u | +0x120 0x%08X +0x130 0x%08X "
          "+0x134 0x%08X +0x138 0x%08X +0x2A0 0x%08X", obj, base, cnt, idx, vm_read32(obj + 0x120),
          vm_read32(obj + 0x130), vm_read32(obj + 0x134), vm_read32(obj + 0x138), vm_read32(obj + 0x2A0));
    char line[1024]; int n = 0;
    const uint32_t lim = cnt > 64 ? 64 : cnt;
    for (uint32_t i = 0; i < lim; i++) {
        uint32_t s = base + i * 96;
        n += snprintf(line + n, sizeof line - n, "[%u]%s=%u ", i, s == slot ? "*" : "", vm_read32(s + 0x18));
        if (n > 900) break;
    }
    logf_("DIAG slot states (* = spun-on slot): %s", line);
    n = 0;
    for (uint32_t o = 0; o < 96; o += 4) n += snprintf(line + n, sizeof line - n, "%08X ", vm_read32(slot + o));
    logf_("DIAG slot 0x%08X words +0x00..+0x5C: %s", slot, line);
}

static DWORD WINAPI watcher(LPVOID arg)
{
    (void)arg;
    uint32_t last_flip = cellGcm_flip_request_count();
    ULONGLONG last_flip_ms = GetTickCount64();
    int stall_logged = 0, req_pending = 0, reported_bc = 0;
    ULONGLONG nudge_ms = 0; uint32_t flips_at_nudge = 0; int nudge_followup = 0;
    uint32_t episode_slot = 0; LONG64 episode_start = 0;
    ULONGLONG last_beat = 0;
    for (;;) {
        Sleep(250);
        const ULONGLONG now = GetTickCount64();
        const uint32_t f = cellGcm_flip_request_count();
        if (f != last_flip) {
            if (stall_logged) logf_("FRAMES RESUMED: flip count %u -> %u after %.1f s without a flip", last_flip, f,
                                     (double)(now - last_flip_ms) / 1000.0);
            last_flip = f; last_flip_ms = now; stall_logged = 0; req_pending = 0;
        }
        if (nudge_followup && now - nudge_ms >= 10000) {
            logf_("NUDGE RESULT: %u flip(s) in the 10 s after the nudge (count %u -> %u)", f - flips_at_nudge,
                  flips_at_nudge, f);
            nudge_followup = 0;
        }
        if (now - last_beat >= 30000) {               /* heartbeat for the measurement */
            last_beat = now;
            logf_("beat: flips %u, nudges %ld", f, (long)g_nudges);
        }
        const ULONGLONG stall = now - last_flip_ms;
        if (stall < (ULONGLONG)s_stall_ms) continue;
        const int spinning = (now - (ULONGLONG)g_spin_last) < 1000 && g_spin_slot != 0;
        if (!stall_logged) {
            stall_logged = 1;
            if (!spinning) {
                logf_("STALL: no new flip for %.1f s (flip count %u); no thread is spinning in the slot wait -- not the "
                      "empty-tail case, no intervention", (double)stall / 1000.0, f);
            } else {
                char nm[65];
                logf_("STALL: no new flip for %.1f s (flip count %u); host tid %ld '%s' (guest tid %ld) spinning in %s "
                      "on slot 0x%08X state %ld for %.1f s (%lld yields)", (double)stall / 1000.0, f,
                      (long)g_spin_host_tid, thread_name_by_host((DWORD)g_spin_host_tid, nm), (long)g_spin_guest_tid,
                      g_spin_site == 0x004F6ABC ? "func_004F6ABC" : "func_004F72D8", (uint32_t)g_spin_slot,
                      (long)g_spin_state, (double)(now - (ULONGLONG)g_spin_start) / 1000.0, (long long)g_spin_iters);
                dump_ring((uint32_t)g_spin_obj, (uint32_t)g_spin_slot);
            }
            if (!reported_bc) {
                reported_bc = 1;
                if (s_spu_on) logf_("SPU (b): not performed -- a running SPU program cannot be moved from the "
                                    "interpreter to lifted code at run time (no lifted code for that path), and a "
                                    "restart would discard its local store and DMA state");
                if (s_present_on) logf_("PRESENT (c): not performed -- re-showing the last image would not advance the "
                                        "game (no new guest frame) and would drive D3D12 off its own thread");
            }
        }
        if (spinning && !req_pending && s_nudge_on && g_nudges < s_max_nudge &&
            now - (ULONGLONG)g_spin_start >= (ULONGLONG)s_stall_ms) {
            if ((uint32_t)g_spin_slot != episode_slot || g_spin_start != episode_start) {
                episode_slot = (uint32_t)g_spin_slot; episode_start = g_spin_start;
            }
            InterlockedIncrement(&g_nudges);
            logf_("NUDGE REQUESTED (a) #%ld: slot 0x%08X (spun %.1f s, stall %.1f s)", (long)g_nudges,
                  (uint32_t)g_spin_slot, (double)(now - (ULONGLONG)g_spin_start) / 1000.0, (double)stall / 1000.0);
            InterlockedExchange(&g_force_slot, g_spin_slot);
            req_pending = 1;
            nudge_ms = now; flips_at_nudge = f; nudge_followup = 1;
        }
        if (req_pending && g_force_slot == 0 && now - nudge_ms > 3000 && stall >= (ULONGLONG)s_stall_ms * 2) {
            req_pending = 0;           /* nudge was applied but frames did not come back: allow the next one */
        }
    }
    return 0;
}

static int env_on(const char* n) { const char* v = getenv(n); return v && v[0] == '1'; }

#if defined(__clang__) || defined(__GNUC__)
__attribute__((constructor))
#endif
static void saud_tail_catcher_start(void)
{
    if (env_on("SAUD_WATCHDOG_OFF")) { fprintf(stderr, "[tail-catcher] off (SAUD_WATCHDOG_OFF=1)\n"); return; }
    s_nudge_on   = !env_on("SAUD_TAILCATCH_NUDGE_OFF");
    s_spu_on     = !env_on("SAUD_TAILCATCH_SPU_OFF");
    s_present_on = !env_on("SAUD_TAILCATCH_PRESENT_OFF");
    const char* v;
    if ((v = getenv("SAUD_TAILCATCH_STALL_MS")) && atol(v) > 0) s_stall_ms = atol(v);
    if ((v = getenv("SAUD_TAILCATCH_MAX")) && atol(v) >= 0) s_max_nudge = atol(v);
    InitializeCriticalSection(&s_lock);
    s_t0 = GetTickCount64();
    const char* dir = getenv("SAUD_TAILCATCH_LOG_DIR");
    SYSTEMTIME st; GetLocalTime(&st);
    char path[MAX_PATH + 64];
    snprintf(path, sizeof path, "%s%swatchdog_%04d%02d%02d-%02d%02d%02d.txt", dir && *dir ? dir : "",
             dir && *dir ? "\\" : "", st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
    if (dir && *dir) CreateDirectoryA(dir, NULL);
    s_log = fopen(path, "wb");
    if (s_log) {
        fprintf(s_log, "# Empty-Tail Catcher (\xD8\xB5\xD9\x8A\xD8\xAF\x20\xD8\xA7\xD9\x84\xD8\xB0\xD9\x8A\xD9\x84\x20"
                       "\xD8\xA7\xD9\x84\xD9\x81\xD8\xA7\xD8\xB1\xD8\xBA) -- SW3Z BLJM60313 side build, pid %lu, "
                       "started %04d-%02d-%02d %02d:%02d:%02d (local time)\n", GetCurrentProcessId(), st.wYear,
                st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
        fprintf(s_log, "# stall %ld ms; nudge(a) %s max %ld; spu(b) %s (report only); present(c) %s (report only)\n",
                s_stall_ms, s_nudge_on ? "ON" : "OFF", s_max_nudge, s_spu_on ? "ON" : "OFF", s_present_on ? "ON" : "OFF");
        fflush(s_log);
    }
    s_on = 1;
    HANDLE h = CreateThread(NULL, 64 * 1024, watcher, NULL, 0, NULL);
    if (h) CloseHandle(h);
    fprintf(stderr, "[tail-catcher] Empty-Tail Catcher on: log %s\n", path);
}
#endif /* _WIN32 */
