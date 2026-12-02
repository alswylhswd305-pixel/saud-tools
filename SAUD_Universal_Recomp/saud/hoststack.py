"""saud.hoststack -- where is every thread of a running (frozen) converted game? Read-only, from outside the process.

  python -m saud.hoststack PID [--map EXE.map] [--frames 24] [--samples 3] [--out FILE]

For each thread of PID: suspend it for an instant, read its CPU context, walk its stack with Windows' own dbghelp
StackWalk64 (x64 unwind data from the loaded modules' .pdata; no PDB needed), resume it. Done --samples times, a short
pause apart, so a thread that is stuck shows the same stack every time and a busy one does not.
Frames are named from the exe's link map (/MAP, written by the engine's project stage): lifted PPU functions are
func_<guest address>, so a frame names the exact PS3 function a thread is in; runtime/HLE functions by their C names;
system DLL frames by module+export where dbghelp knows it.
Only the given process is touched, and only to read: SuspendThread/ResumeThread around GetThreadContext. Use it on a
game the engine/harness started. Nothing is written except --out.
"""
import argparse, bisect, ctypes, ctypes.wintypes as W, os, re, sys, time
from collections import Counter

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
dbg = ctypes.WinDLL("dbghelp", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

PROCESS_ALL = 0x0400 | 0x0010 | 0x0008          # QUERY_INFORMATION | VM_READ | VM_OPERATION
THREAD_ACCESS = 0x0002 | 0x0008 | 0x0040        # SUSPEND_RESUME | GET_CONTEXT | QUERY_INFORMATION
TH32CS_SNAPTHREAD = 0x4
CONTEXT_FULL = 0x10000B                         # CONTEXT_AMD64 | CONTROL | INTEGER | FLOATING_POINT


class THREADENTRY32(ctypes.Structure):
    _fields_ = [("dwSize", W.DWORD), ("cntUsage", W.DWORD), ("th32ThreadID", W.DWORD), ("th32OwnerProcessID", W.DWORD),
                ("tpBasePri", W.LONG), ("tpDeltaPri", W.LONG), ("dwFlags", W.DWORD)]


class M128A(ctypes.Structure):
    _fields_ = [("Low", ctypes.c_uint64), ("High", ctypes.c_int64)]


class CONTEXT(ctypes.Structure):                 # x64 CONTEXT, 16-byte aligned (allocated aligned below)
    _fields_ = [("P1Home", ctypes.c_uint64), ("P2Home", ctypes.c_uint64), ("P3Home", ctypes.c_uint64),
                ("P4Home", ctypes.c_uint64), ("P5Home", ctypes.c_uint64), ("P6Home", ctypes.c_uint64),
                ("ContextFlags", W.DWORD), ("MxCsr", W.DWORD),
                ("SegCs", W.WORD), ("SegDs", W.WORD), ("SegEs", W.WORD), ("SegFs", W.WORD), ("SegGs", W.WORD),
                ("SegSs", W.WORD), ("EFlags", W.DWORD),
                ("Dr0", ctypes.c_uint64), ("Dr1", ctypes.c_uint64), ("Dr2", ctypes.c_uint64), ("Dr3", ctypes.c_uint64),
                ("Dr6", ctypes.c_uint64), ("Dr7", ctypes.c_uint64),
                ("Rax", ctypes.c_uint64), ("Rcx", ctypes.c_uint64), ("Rdx", ctypes.c_uint64), ("Rbx", ctypes.c_uint64),
                ("Rsp", ctypes.c_uint64), ("Rbp", ctypes.c_uint64), ("Rsi", ctypes.c_uint64), ("Rdi", ctypes.c_uint64),
                ("R8", ctypes.c_uint64), ("R9", ctypes.c_uint64), ("R10", ctypes.c_uint64), ("R11", ctypes.c_uint64),
                ("R12", ctypes.c_uint64), ("R13", ctypes.c_uint64), ("R14", ctypes.c_uint64), ("R15", ctypes.c_uint64),
                ("Rip", ctypes.c_uint64), ("FltSave", ctypes.c_byte * 512), ("VectorRegister", M128A * 26),
                ("VectorControl", ctypes.c_uint64), ("DebugControl", ctypes.c_uint64),
                ("LastBranchToRip", ctypes.c_uint64), ("LastBranchFromRip", ctypes.c_uint64),
                ("LastExceptionToRip", ctypes.c_uint64), ("LastExceptionFromRip", ctypes.c_uint64)]


class ADDRESS64(ctypes.Structure):
    _fields_ = [("Offset", ctypes.c_uint64), ("Segment", W.WORD), ("Mode", W.DWORD)]


class KDHELP64(ctypes.Structure):
    _fields_ = [("Thread", ctypes.c_uint64), ("ThCallbackStack", W.DWORD), ("ThCallbackBStore", W.DWORD),
                ("NextCallback", W.DWORD), ("FramePointer", W.DWORD), ("KiCallUserMode", ctypes.c_uint64),
                ("KeUserCallbackDispatcher", ctypes.c_uint64), ("SystemRangeStart", ctypes.c_uint64),
                ("KiUserExceptionDispatcher", ctypes.c_uint64), ("StackBase", ctypes.c_uint64),
                ("StackLimit", ctypes.c_uint64), ("BuildVersion", W.DWORD), ("RetpolineStubFunctionTableSize", W.DWORD),
                ("RetpolineStubFunctionTable", ctypes.c_uint64), ("RetpolineStubOffset", W.DWORD),
                ("RetpolineStubSize", W.DWORD), ("Reserved0", ctypes.c_uint64 * 2)]


class STACKFRAME64(ctypes.Structure):
    _fields_ = [("AddrPC", ADDRESS64), ("AddrReturn", ADDRESS64), ("AddrFrame", ADDRESS64), ("AddrStack", ADDRESS64),
                ("AddrBStore", ADDRESS64), ("FuncTableEntry", ctypes.c_void_p), ("Params", ctypes.c_uint64 * 4),
                ("Far", W.BOOL), ("Virtual", W.BOOL), ("Reserved", ctypes.c_uint64 * 3), ("KdHelp", KDHELP64)]


class SYMBOL_INFO(ctypes.Structure):
    _fields_ = [("SizeOfStruct", W.ULONG), ("TypeIndex", W.ULONG), ("Reserved", ctypes.c_uint64 * 2), ("Index", W.ULONG),
                ("Size", W.ULONG), ("ModBase", ctypes.c_uint64), ("Flags", W.ULONG), ("Value", ctypes.c_uint64),
                ("Address", ctypes.c_uint64), ("Register", W.ULONG), ("Scope", W.ULONG), ("Tag", W.ULONG),
                ("NameLen", W.ULONG), ("MaxNameLen", W.ULONG), ("Name", ctypes.c_char * 256)]


dbg.StackWalk64.argtypes = [W.DWORD, W.HANDLE, W.HANDLE, ctypes.POINTER(STACKFRAME64), ctypes.c_void_p,
                            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
dbg.SymFunctionTableAccess64.restype = ctypes.c_void_p
dbg.SymFunctionTableAccess64.argtypes = [W.HANDLE, ctypes.c_uint64]
dbg.SymGetModuleBase64.restype = ctypes.c_uint64
dbg.SymGetModuleBase64.argtypes = [W.HANDLE, ctypes.c_uint64]
dbg.SymInitialize.argtypes = [W.HANDLE, ctypes.c_char_p, W.BOOL]
dbg.SymFromAddr.argtypes = [W.HANDLE, ctypes.c_uint64, ctypes.POINTER(ctypes.c_uint64), ctypes.POINTER(SYMBOL_INFO)]
k32.OpenThread.restype = W.HANDLE
k32.OpenProcess.restype = W.HANDLE
k32.GetThreadContext.argtypes = [W.HANDLE, ctypes.c_void_p]
k32.SuspendThread.argtypes = [W.HANDLE]
k32.ResumeThread.argtypes = [W.HANDLE]


def threads_of(pid):
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0)
    te = THREADENTRY32(); te.dwSize = ctypes.sizeof(te); out = []
    ok = k32.Thread32First(snap, ctypes.byref(te))
    while ok:
        if te.th32OwnerProcessID == pid:
            out.append(te.th32ThreadID)
        ok = k32.Thread32Next(snap, ctypes.byref(te))
    k32.CloseHandle(snap)
    return out


def exe_base(hproc):
    mods = (ctypes.c_void_p * 1024)(); need = W.DWORD()
    psapi.EnumProcessModulesEx(hproc, mods, ctypes.sizeof(mods), ctypes.byref(need), 3)
    return mods[0] or 0


def load_map(path):
    """lld/link /MAP: ' 0001:00000123  name  0000000140001123 ...' -> sorted [(rva, name)]"""
    syms, base = [], 0x140000000
    rx = re.compile(r"^\s*[0-9a-fA-F]{4}:[0-9a-fA-F]{8}\s+(\S+)\s+([0-9a-fA-F]{8,16})\b")
    for ln in open(path, encoding="latin1", errors="replace"):
        m = re.search(r"Preferred load address is ([0-9a-fA-F]+)", ln)
        if m:
            base = int(m.group(1), 16); continue
        m = rx.match(ln)
        if m:
            va = int(m.group(2), 16)
            if va >= base:
                syms.append((va - base, m.group(1)))
    syms.sort()
    return [s[0] for s in syms], [s[1] for s in syms]


def walk(hproc, tid, nframes):
    ht = k32.OpenThread(THREAD_ACCESS, False, tid)
    if not ht:
        return None
    buf = ctypes.create_string_buffer(ctypes.sizeof(CONTEXT) + 16)
    addr = (ctypes.addressof(buf) + 15) & ~15
    ctx = CONTEXT.from_address(addr); ctx.ContextFlags = CONTEXT_FULL
    pcs = []
    if k32.SuspendThread(ht) != 0xFFFFFFFF:
        try:
            if k32.GetThreadContext(ht, addr):
                sf = STACKFRAME64()
                sf.AddrPC.Offset, sf.AddrPC.Mode = ctx.Rip, 3
                sf.AddrFrame.Offset, sf.AddrFrame.Mode = ctx.Rbp, 3
                sf.AddrStack.Offset, sf.AddrStack.Mode = ctx.Rsp, 3
                for _ in range(nframes):
                    if not dbg.StackWalk64(0x8664, hproc, ht, ctypes.byref(sf), addr, None,
                                           ctypes.cast(dbg.SymFunctionTableAccess64, ctypes.c_void_p),
                                           ctypes.cast(dbg.SymGetModuleBase64, ctypes.c_void_p), None):
                        break
                    if not sf.AddrPC.Offset:
                        break
                    pcs.append(sf.AddrPC.Offset)
        finally:
            k32.ResumeThread(ht)
    k32.CloseHandle(ht)
    return pcs


def name_of(hproc, pc, base, rvas, names):
    if base and rvas and base <= pc < base + 0x40000000:
        i = bisect.bisect_right(rvas, pc - base) - 1
        if i >= 0:
            return f"{names[i]}+0x{pc - base - rvas[i]:X}"
    si = SYMBOL_INFO(); si.SizeOfStruct = 88; si.MaxNameLen = 255; disp = ctypes.c_uint64()
    if dbg.SymFromAddr(hproc, pc, ctypes.byref(disp), ctypes.byref(si)):
        return f"{si.Name.decode(errors='replace')}+0x{disp.value:X}"
    return f"0x{pc:X}"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("pid", type=int); ap.add_argument("--map"); ap.add_argument("--frames", type=int, default=24)
    ap.add_argument("--samples", type=int, default=3); ap.add_argument("--out")
    a = ap.parse_args(argv)
    hproc = k32.OpenProcess(PROCESS_ALL, False, a.pid)
    if not hproc:
        raise SystemExit(f"cannot open process {a.pid}")
    dbg.SymSetOptions(0x2 | 0x4)                          # UNDNAME | DEFERRED_LOADS
    dbg.SymInitialize(hproc, None, True)
    base = exe_base(hproc)
    rvas, names = load_map(a.map) if a.map and os.path.isfile(a.map) else ([], [])
    seen = {}
    for s in range(a.samples):
        for tid in threads_of(a.pid):
            pcs = walk(hproc, tid, a.frames)
            if pcs is None:
                continue
            stack = tuple(name_of(hproc, pc, base, rvas, names) for pc in pcs)
            seen.setdefault(tid, []).append(stack)
        time.sleep(0.4)
    lines = [f"# saud.hoststack pid {a.pid}: {len(seen)} threads x {a.samples} samples; map: {a.map or '-'}; exe base 0x{base:X}"]
    for tid, stacks in seen.items():
        c = Counter(stacks); top, k = c.most_common(1)[0]
        state = "SAME stack in every sample (blocked/stuck)" if k == len(stacks) else f"{len(c)} different stacks (running)"
        lines.append(f"\n== thread {tid}: {state}")
        lines += [f"   {f}" for f in top]
    txt = "\n".join(lines)
    print(txt)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(txt + "\n")
    dbg.SymCleanup(hproc); k32.CloseHandle(hproc)


if __name__ == "__main__":
    main()
