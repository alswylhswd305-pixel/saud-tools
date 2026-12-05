"""thread_sampler.py -- read-only per-thread CPU sampler (Salem 2026-12-05). python thread_sampler.py PROCNAME OUT.csv
Once per second: epoch, tid, thread name (GetThreadDescription), Win32 start address, cumulative cpu_ms, kernel_ms. Only reads."""
import ctypes, ctypes.wintypes as wt, subprocess, sys, time
k = ctypes.WinDLL("kernel32", use_last_error=True); nt = ctypes.WinDLL("ntdll")
class TE(ctypes.Structure): _fields_ = [("sz", wt.DWORD), ("us", wt.DWORD), ("tid", wt.DWORD), ("owner", wt.DWORD), ("bp", wt.LONG), ("dp", wt.LONG), ("fl", wt.DWORD)]
k.CreateToolhelp32Snapshot.restype = wt.HANDLE; k.OpenThread.restype = wt.HANDLE
k.GetThreadDescription.argtypes = [wt.HANDLE, ctypes.POINTER(ctypes.c_wchar_p)]
def pid_of(name):
    for l in subprocess.run(["tasklist", "/fi", "imagename eq " + name, "/fo", "csv", "/nh"], capture_output=True, text=True).stdout.splitlines():
        p = l.replace('"', '').split(",")
        if p[0].lower() == name.lower(): return int(p[1])
def ft(f): return (f.dwHighDateTime << 32 | f.dwLowDateTime) / 10000.0
name, out = sys.argv[1], sys.argv[2]
pid = None
while not pid: pid = pid_of(name); time.sleep(0.5)
f = open(out, "w"); f.write("epoch,tid,name,start,cpu_ms,kernel_ms\n"); meta = {}
while True:
    snap = k.CreateToolhelp32Snapshot(4, 0); te = TE(); te.sz = ctypes.sizeof(te); n = 0; now = time.time()
    ok = k.Thread32First(snap, ctypes.byref(te))
    while ok:
        if te.owner == pid:
            h = k.OpenThread(0x0840, False, te.tid)
            if h:
                c, e, kr, u = wt.FILETIME(), wt.FILETIME(), wt.FILETIME(), wt.FILETIME()
                if k.GetThreadTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(kr), ctypes.byref(u)):
                    if te.tid not in meta:
                        s = ctypes.c_wchar_p(); nm = ""
                        if k.GetThreadDescription(h, ctypes.byref(s)) >= 0 and s.value: nm = s.value
                        a = ctypes.c_void_p(0); nt.NtQueryInformationThread(h, 9, ctypes.byref(a), 8, None)
                        meta[te.tid] = (nm, a.value or 0)
                    nm, a = meta[te.tid]
                    f.write("%.3f,%d,%s,0x%x,%.1f,%.1f\n" % (now, te.tid, nm.replace(",", ";"), a, ft(kr) + ft(u), ft(kr))); n += 1
                k.CloseHandle(h)
        ok = k.Thread32Next(snap, ctypes.byref(te))
    k.CloseHandle(snap); f.flush()
    if n == 0 and not pid_of(name): break
    time.sleep(max(0, 1.0 - (time.time() - now)))