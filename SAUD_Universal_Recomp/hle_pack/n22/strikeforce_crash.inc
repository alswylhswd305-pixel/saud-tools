/* Strikeforce port: crash reporter. A hard crash (0xC0000005) printed nothing,
 * so the Loading exit could not be classified. Chains to the previous
 * unhandled-exception filter (ps3_stdio's flush) after printing. */
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
extern "C" PPU_THREAD_LOCAL ppu_context* g_active_ctx;
extern "C" uint8_t* vm_base;
static LPTOP_LEVEL_EXCEPTION_FILTER s_sf_prev_filter;
extern "C" void ps3_hle_unresolved_flush(void);
extern "C" unsigned g_sf_rsx_ring_m[512], g_sf_rsx_ring_d[512]; extern "C" volatile unsigned g_sf_rsx_ring_pos;
extern "C" uint32_t g_sf_hle_ring_nid[256], g_sf_hle_ring_lr[256]; extern "C" volatile uint32_t g_sf_hle_ring_pos;
/* In-process minidump: <exe>\..\..\..\sfauto\dumps\MyGameRecomp_<pid>_<tick>.dmp
 * (the test copy's own folder; no registry, nothing installed) plus a module
 * list beside it. dbghelp is loaded at crash time, so nothing new is linked. */
typedef BOOL (WINAPI *sf_mdwd_fn)(HANDLE, DWORD, HANDLE, int, void*, void*, void*);
static void sf_write_minidump(EXCEPTION_POINTERS* ep)
{
    char exe[MAX_PATH]; GetModuleFileNameA(NULL, exe, MAX_PATH);
    for (int up = 0; up < 3; up++) { char* s = strrchr(exe, '\\'); if (s) *s = 0; }   /* drop exe, bld, port */
    char dir[MAX_PATH + 32]; snprintf(dir, sizeof dir, "%s\\sfauto\\dumps", exe);
    CreateDirectoryA(dir, NULL);
    char path[MAX_PATH + 96];
    snprintf(path, sizeof path, "%s\\MyGameRecomp_%lu_%lu.dmp", dir, GetCurrentProcessId(), GetTickCount());
    HMODULE dh = LoadLibraryA("dbghelp.dll");
    sf_mdwd_fn mdwd = dh ? (sf_mdwd_fn)GetProcAddress(dh, "MiniDumpWriteDump") : NULL;
    HANDLE f = CreateFileA(path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (mdwd && f != INVALID_HANDLE_VALUE) {
        struct { DWORD tid; EXCEPTION_POINTERS* ep; BOOL client; } mei = { GetCurrentThreadId(), ep, FALSE };
        /* MiniDumpWithDataSegs | WithHandleData | WithThreadInfo | WithIndirectlyReferencedMemory:
         * stacks, globals and what they point at, without the 4 GB guest arena. */
        const DWORD type = 0x1 | 0x4 | 0x1000 | 0x40;
        BOOL ok = mdwd(GetCurrentProcess(), GetCurrentProcessId(), f, (int)type, &mei, NULL, NULL);
        fprintf(stderr, "[sf-crash] minidump %s: %s\n", ok ? "written" : "FAILED", path);
    } else fprintf(stderr, "[sf-crash] minidump unavailable (dbghelp=%p)\n", (void*)dh);
    if (f != INVALID_HANDLE_VALUE) CloseHandle(f);
    char mpath[MAX_PATH + 112]; snprintf(mpath, sizeof mpath, "%s.modules.txt", path);
    FILE* mf = fopen(mpath, "w");
    if (mf) {
        HMODULE mods[512]; DWORD need = 0;
        typedef BOOL (WINAPI *epm_fn)(HANDLE, HMODULE*, DWORD, LPDWORD);
        typedef DWORD (WINAPI *gmfn_fn)(HANDLE, HMODULE, LPSTR, DWORD);
        HMODULE ps = LoadLibraryA("psapi.dll");
        epm_fn epm = ps ? (epm_fn)GetProcAddress(ps, "EnumProcessModules") : NULL;
        if (epm && epm(GetCurrentProcess(), mods, sizeof mods, &need)) {
            for (DWORD i = 0; i < need / sizeof(HMODULE) && i < 512; i++) {
                char nm[MAX_PATH]; GetModuleFileNameA(mods[i], nm, MAX_PATH);
                IMAGE_NT_HEADERS* nt = (IMAGE_NT_HEADERS*)((uintptr_t)mods[i] + ((IMAGE_DOS_HEADER*)mods[i])->e_lfanew);
                fprintf(mf, "%p %08lX %s\n", (void*)mods[i], (unsigned long)nt->OptionalHeader.SizeOfImage, nm);
            }
        }
        fclose(mf);
    }
}
static LONG WINAPI sf_crash_filter(EXCEPTION_POINTERS* ep)
{
    EXCEPTION_RECORD* er = ep->ExceptionRecord; CONTEXT* c = ep->ContextRecord;
    HMODULE mod = GetModuleHandleA(NULL);
    const uintptr_t base = (uintptr_t)mod;
    fprintf(stderr, "\n[sf-crash] code=0x%08lX rip=%p rva=0x%llX tid=%lu\n", (unsigned long)er->ExceptionCode,
            er->ExceptionAddress, (unsigned long long)((uintptr_t)er->ExceptionAddress - base), GetCurrentThreadId());
    if (er->ExceptionCode == EXCEPTION_ACCESS_VIOLATION && er->NumberParameters >= 2) {
        const unsigned long long fa = (unsigned long long)er->ExceptionInformation[1];
        const unsigned long long vb = (unsigned long long)(uintptr_t)vm_base;
        fprintf(stderr, "[sf-crash] %s fault address 0x%llX%s", er->ExceptionInformation[0] == 1 ? "write" : (er->ExceptionInformation[0] == 8 ? "exec" : "read"), fa,
                (vb && fa >= vb && fa < vb + 0x100000000ull) ? "" : " (outside guest arena)\n");
        if (vb && fa >= vb && fa < vb + 0x100000000ull) fprintf(stderr, " = guest EA 0x%08llX\n", fa - vb);
    }
    fprintf(stderr, "[sf-crash] rax=%llX rbx=%llX rcx=%llX rdx=%llX rsi=%llX rdi=%llX rsp=%llX rbp=%llX r8=%llX r9=%llX\n",
            c->Rax, c->Rbx, c->Rcx, c->Rdx, c->Rsi, c->Rdi, c->Rsp, c->Rbp, c->R8, c->R9);
    ppu_context* g = g_active_ctx;
    if (g) fprintf(stderr, "[sf-crash] guest(this thread) lr=0x%08X ctr=0x%08X r1=0x%08X r3=0x%08X r4=0x%08X r5=0x%08X\n",
                   (uint32_t)g->lr, (uint32_t)g->ctr, (uint32_t)g->gpr[1], (uint32_t)g->gpr[3], (uint32_t)g->gpr[4], (uint32_t)g->gpr[5]);
    else fprintf(stderr, "[sf-crash] no guest PPU context on this thread (host/SPU/RSX thread)\n");
    /* Return-address candidates on the host stack inside the exe image. */
    IMAGE_NT_HEADERS* nt = (IMAGE_NT_HEADERS*)(base + ((IMAGE_DOS_HEADER*)base)->e_lfanew);
    const uintptr_t end = base + nt->OptionalHeader.SizeOfImage;
    uintptr_t* sp = (uintptr_t*)c->Rsp; int n = 0;
    fprintf(stderr, "[sf-crash] stack rvas:");
    for (int i = 0; i < 4096 && n < 40; i++) {
        uintptr_t v; if (IsBadReadPtr(sp + i, sizeof v)) break; v = sp[i];
        if (v > base + 0x1000 && v < end) { fprintf(stderr, " %llX", (unsigned long long)(v - base)); n++; }
    }
    fprintf(stderr, "\n");
    /* Which loaded module holds the faulting address (for faults outside the exe). */
    { HMODULE fm = NULL;
      if (GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                             (LPCSTR)er->ExceptionAddress, &fm) && fm) {
          char nm[MAX_PATH]; GetModuleFileNameA(fm, nm, MAX_PATH);
          fprintf(stderr, "[sf-crash] fault module %s +0x%llX\n", nm, (unsigned long long)((uintptr_t)er->ExceptionAddress - (uintptr_t)fm)); } }
    fflush(stderr);
    /* Last RSX methods / HLE imports before the fault (newest last). */
    { char rp[64]; snprintf(rp, sizeof rp, "sf_crash_ring_%lu.txt", GetCurrentProcessId());
      FILE* rf = fopen(rp, "w");
      unsigned rp0 = g_sf_rsx_ring_pos, hp0 = g_sf_hle_ring_pos;
      fprintf(stderr, "[sf-crash] last HLE imports (oldest..newest):");
      for (unsigned i = (hp0 > 256 ? hp0 - 256 : 0); i < hp0; i++) {
          if (rf) fprintf(rf, "hle %u nid=0x%08X lr=0x%08X%s", i, g_sf_hle_ring_nid[i & 255], g_sf_hle_ring_lr[i & 255], "\n");
          if (i + 24 >= hp0) fprintf(stderr, " %08X@%08X", g_sf_hle_ring_nid[i & 255], g_sf_hle_ring_lr[i & 255]); }
      fprintf(stderr, "\n[sf-crash] last RSX methods:");
      for (unsigned i = (rp0 > 512 ? rp0 - 512 : 0); i < rp0; i++) {
          if (rf) fprintf(rf, "rsx %u m=0x%04X d=0x%08X%s", i, g_sf_rsx_ring_m[i & 511], g_sf_rsx_ring_d[i & 511], "\n");
          if (i + 24 >= rp0) fprintf(stderr, " %04X=%08X", g_sf_rsx_ring_m[i & 511], g_sf_rsx_ring_d[i & 511]); }
      fprintf(stderr, "\n"); if (rf) fclose(rf); fflush(stderr); }
    ps3_hle_unresolved_flush();
    sf_write_minidump(ep);
    fflush(stderr); fflush(stdout);
    return s_sf_prev_filter ? s_sf_prev_filter(ep) : EXCEPTION_CONTINUE_SEARCH;
}
/* SF_THREADDUMP=<secs>: every <secs>, print each guest PPU thread's lr + guest
 * stack and which guest threads are inside an HLE call -- names what the
 * "Now Loading" loader thread is blocked on. Diagnostic only, off by default. */
using sf_ovis::be32;
/* SF_JOBDUMP: the three job handles func_0011A230 waits on (table at *(toc-0x5B6C)),
 * the two counters func_005447CC spins on, and each PS3SPUMOC LFQueue header. */
static void sf_dump_line(const char* tag, uint32_t ea, uint32_t n)
{
    fprintf(stderr, "[sf-job] %s @%08X:", tag, ea);
    for (uint32_t o = 0; o < n; o += 4) fprintf(stderr, "%s%08X", (o % 32) ? " " : "\n[sf-job]   ", be32(ea + o));
    fprintf(stderr, "\n");
}
static void sf_job_dump(void)
{
    const uint32_t G = be32(0x00817E20 - 0x5B6C);
    fprintf(stderr, "[sf-job] table G=%08X\n", G);
    if (!G || G >= 0xF0000000u) return;
    for (int k = 0; k < 3; k++) {
        const uint32_t h = be32(G + 4 * k);
        if (!h || h >= 0xF0000000u) { fprintf(stderr, "[sf-job] h%d=%08X\n", k, h); continue; }
        const uint32_t P = be32(h + 0xC); const uint32_t i = P ? be32(P + 0xC) : 0;
        const uint32_t W = P + i * 56 + 0x1C;
        fprintf(stderr, "[sf-job] h%d=%08X P=%08X idx=%u W=%08X *W=%08X h+38=%08X\n", k, h, P, i, W, P ? be32(W) : 0, be32(h + 0x38));
        sf_dump_line("h", h, 0x60);
        if (P) sf_dump_line("P", P, 0x90);
    }
    const uint32_t qs[3] = {0x14CBB600, 0x14D22680, 0x14D89700};
    for (int k = 0; k < 3; k++) sf_dump_line("q", qs[k], 0x80);
    { const char* e = getenv("SF_DUMPQ"); while (e && *e) { uint32_t a = (uint32_t)strtoul(e, (char**)&e, 16); if (a) sf_dump_line("qx", a, 0x80); if (*e == ',') e++; else break; } }
}extern "C" void ppu_report_guest_lrs(void);
extern "C" const char* g_hle_inflight[64];
static DWORD WINAPI sf_threaddump_thread(LPVOID p)
{
    const DWORD ms = (DWORD)(uintptr_t)p;
    for (int round = 1;; round++) {
        Sleep(ms);
        fprintf(stderr, "[sf-tdump] ---- round %d (t=%lus) ----\n", round, (unsigned long)(round * (ms / 1000)));
        for (unsigned t = 0; t < 64u; t++) { const char* n = g_hle_inflight[t]; if (n) fprintf(stderr, "[sf-tdump] guest-tid %u inside HLE %s\n", t, n); }
        ppu_report_guest_lrs();
        sf_job_dump();
        fflush(stderr);
    }
}
/* SF_MOC_UNSTICK=1 (DEBUG ONLY): if a MOC job handle's h+0x38 counter (which
 * func_005447CC spins on) stays non-zero for 2 s, zero it and log. Tests whether
 * the stuck counter is the only thing between Now Loading and the stage. */
static DWORD WINAPI sf_unstick_thread(LPVOID)
{
    unsigned stuck[3] = {0, 0, 0}; unsigned fixes = 0;
    const char* ue = getenv("SF_MOC_UNSTICK"); int ums = ue ? atoi(ue) : 2000; if (ums < 20) ums = 2000; const unsigned lim = (unsigned)(ums / 10);
    for (;;) {
        Sleep(10);
        const uint32_t G = be32(0x00817E20 - 0x5B6C);
        if (!G || G >= 0xF0000000u) continue;
        for (int k = 0; k < 3; k++) {
            const uint32_t h = be32(G + 4 * k);
            if (!h || h >= 0xF0000000u) { stuck[k] = 0; continue; }
            const uint32_t v = be32(h + 0x38);
            if (!v) { stuck[k] = 0; continue; }
            if (++stuck[k] >= lim) {
                vm_base[h + 0x38] = vm_base[h + 0x39] = vm_base[h + 0x3A] = vm_base[h + 0x3B] = 0;
                stuck[k] = 0;
                if (fixes++ < 50) fprintf(stderr, "[sf-unstick] h%d=0x%08X counter h+0x38 was %u for SF_MOC_UNSTICK ms -> forced 0 (#%u)\n", k, h, v, fixes);
            }
        }
    }
}static void sf_start_threaddump(void)
{
    if (getenv("SF_MOC_UNSTICK")) CreateThread(NULL, 0, sf_unstick_thread, NULL, 0, NULL);
    const char* e = getenv("SF_THREADDUMP"); if (!e || atoi(e) <= 0) return;
    CreateThread(NULL, 0, sf_threaddump_thread, (LPVOID)(uintptr_t)(atoi(e) * 1000), 0, NULL);
}
static void sf_install_crash_filter(void) { s_sf_prev_filter = SetUnhandledExceptionFilter(sf_crash_filter); fprintf(stderr, "[sf-crash] filter installed\n"); sf_start_threaddump(); }
#else
static void sf_install_crash_filter(void) {}
#endif
