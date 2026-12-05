"""memscan.py -- read-only scan of a running game process that WE started (our exe or the sandbox RPCS3), taken when
its window matches a reference picture: find map-placement positions stored as big-endian floats (PS3 memory is
big-endian in both).  For each (x, z) pair: every place where BE float x is followed by BE float z within 64 bytes.
Nothing is written to the process (OpenProcess with PROCESS_QUERY_INFORMATION | PROCESS_VM_READ only).

  python memscan.py --proc SAUD_PS3_BLJM60313_capdiag.exe --ref REF.jpg --out scan.json
         --missing "14500,58500;15500,58500" --present "15500,65000;20500,61500" [--thr 0.95] [--wait 900]
"""
import argparse, ctypes, ctypes.wintypes as wt, json, os, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ref_record import windows_of, grab, user32
from rpcs3_rsxcap import thumb_im
from frame_match import ncc
from PIL import Image

k32 = ctypes.windll.kernel32


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p), ("AllocationProtect", wt.DWORD),
                ("PartitionId", wt.WORD), ("RegionSize", ctypes.c_size_t), ("State", wt.DWORD), ("Protect", wt.DWORD),
                ("Type", wt.DWORD)]


class PE32(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD), ("th32DefaultHeapID", ctypes.c_void_p),
                ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD), ("th32ParentProcessID", wt.DWORD),
                ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD), ("szExeFile", ctypes.c_wchar * 260)]


def find_pid(name):
    snap = k32.CreateToolhelp32Snapshot(2, 0); e = PE32(); e.dwSize = ctypes.sizeof(e); pid = None
    ok = k32.Process32FirstW(snap, ctypes.byref(e))
    while ok:
        if e.szExeFile.lower() == name.lower():
            pid = e.th32ProcessID
        ok = k32.Process32NextW(snap, ctypes.byref(e))
    k32.CloseHandle(snap)
    return pid


def scan(pid, pairs, stop_rec=False):
    k32.OpenProcess.restype = wt.HANDLE
    h = k32.OpenProcess(0x0400 | 0x0010, False, pid)
    if not h:
        raise SystemExit(f"OpenProcess failed ({k32.GetLastError()})")
    k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.POINTER(MBI), ctypes.c_size_t]
    k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    pats = {p: (struct.pack(">f", p[0]), struct.pack(">f", p[1])) for p in pairs}
    hits = {f"{p[0]},{p[1]}": [] for p in pairs}
    addr = 0; mbi = MBI(); scanned = 0; t0 = time.time()
    while k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
        base = mbi.BaseAddress or 0; size = mbi.RegionSize
        readable = mbi.State == 0x1000 and not (mbi.Protect & 0x101) and (mbi.Protect & 0xEE)
        if readable and size < (1 << 34):
            off = 0; CH = 64 << 20
            while off < size:
                n = min(CH + 64, size - off); buf = ctypes.create_string_buffer(n); got = ctypes.c_size_t(0)
                if k32.ReadProcessMemory(h, ctypes.c_void_p(base + off), buf, n, ctypes.byref(got)) and got.value:
                    b = buf.raw[:got.value]; scanned += got.value
                    for p, (px, pz) in pats.items():
                        i = b.find(px)
                        while i != -1 and i < CH:
                            j = b.find(pz, i + 4, i + 68)
                            if j != -1:
                                hits[f"{p[0]},{p[1]}"].append({"host": hex(base + off + i), "region": hex(base), "dz": j - i,
                                                              "ctx": b[max(0, i - 16):i + 48].hex()})
                                if stop_rec and j - i == 8 and i >= 16 and b[i - 8:i - 4] == b"\0\0\0\1":
                                    k32.CloseHandle(h)          # quick mode: first placement record is enough
                                    return hits, scanned, time.time() - t0
                            i = b.find(px, i + 1)
                off += CH
        addr = base + size
        if addr >= (1 << 47):
            break
    k32.CloseHandle(h)
    return hits, scanned, time.time() - t0


def dump(pid, host, size, path):
    """Read [host - size/2, host + size/2) (clipped to the containing committed region) into path; returns its start."""
    h = k32.OpenProcess(0x0400 | 0x0010, False, pid); mbi = MBI()
    k32.VirtualQueryEx(h, ctypes.c_void_p(host), ctypes.byref(mbi), ctypes.sizeof(mbi))
    lo = max(mbi.BaseAddress or 0, host - size // 2); hi = min((mbi.BaseAddress or 0) + mbi.RegionSize, host + size // 2)
    buf = ctypes.create_string_buffer(hi - lo); got = ctypes.c_size_t(0)
    k32.ReadProcessMemory(h, ctypes.c_void_p(lo), buf, hi - lo, ctypes.byref(got)); k32.CloseHandle(h)
    open(path, "wb").write(buf.raw[:got.value])
    return lo, got.value, mbi.BaseAddress or 0, mbi.RegionSize


def guest_dump(pid, host_base, spec, outdir):
    """Dump guest ranges.  spec = "name:lo:size;..." (hex ok).  host = host_base + guest.  Pages that cannot be read
    are written as zeros (unmapped guest memory).  Returns {name: {lo, size, read_bytes}}."""
    h = k32.OpenProcess(0x0400 | 0x0010, False, pid); res = {}
    for part in [p for p in spec.split(";") if p]:
        name, lo, size = part.split(":"); lo = int(lo, 0); size = int(size, 0)
        out = bytearray(size); okb = 0; CH = 1 << 20
        for off in range(0, size, CH):
            n = min(CH, size - off); buf = ctypes.create_string_buffer(n); got = ctypes.c_size_t(0)
            if k32.ReadProcessMemory(h, ctypes.c_void_p(host_base + lo + off), buf, n, ctypes.byref(got)) and got.value == n:
                out[off:off + n] = buf.raw; okb += n; continue
            for po in range(0, n, 4096):                    # page by page
                pb = ctypes.create_string_buffer(4096)
                if k32.ReadProcessMemory(h, ctypes.c_void_p(host_base + lo + off + po), pb, 4096, ctypes.byref(got)) and got.value:
                    out[off + po:off + po + got.value] = pb.raw[:got.value]; okb += got.value
        open(os.path.join(outdir, f"guest_{name}_{lo:08X}.bin"), "wb").write(out)
        res[name] = {"lo": hex(lo), "size": hex(size), "read_bytes": okb}
    k32.CloseHandle(h)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--guest-dump", default="", help='"name:guest_lo:size;..." dumped at the match; the host base comes '
                                                       "from the first missing placement record (its +0xB4 word is its "
                                                       "own guest address)")
    ap.add_argument("--proc", required=True); ap.add_argument("--ref", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--missing", default=""); ap.add_argument("--present", default="")
    ap.add_argument("--thr", type=float, default=0.95); ap.add_argument("--wait", type=float, default=900)
    ap.add_argument("--dump-size", type=int, default=1 << 20)   # bytes around the first placement record of a missing key
    ap.add_argument("--dpi", action="store_true")      # RPCS3 (Qt, per-monitor DPI aware) needs it; our exe must not
    ap.add_argument("--watch", help="frames folder of the recorder: match its newest jpg instead of grabbing the window "
                                    "(a second PrintWindow grabber slows the game down)")
    a = ap.parse_args()
    if a.dpi:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass
    parse = lambda s: [tuple(float(v) for v in x.split(",")) for x in s.split(";") if x]
    miss, pres = parse(a.missing), parse(a.present)
    ref = thumb_im(Image.open(a.ref)); t0 = time.time(); pid = None; best = 0.0
    while time.time() - t0 < a.wait:
        pid = pid or find_pid(a.proc)
        if not pid:
            time.sleep(1); continue
        if a.watch:
            fr = sorted(f for f in os.listdir(a.watch) if f.startswith("f_") and f.endswith(".jpg")) if os.path.isdir(a.watch) else []
            im = None
            if len(fr) >= 2:                               # the newest one may still be being written
                try:
                    im = Image.open(os.path.join(a.watch, fr[-2])); im.load()
                except Exception:
                    im = None
        else:
            ws = windows_of(pid)
            im = grab(ws[0]) if ws else None
        if im is not None:
            g, e = thumb_im(im); s = ncc(g, ref[0]); best = max(best, s)
            if s >= a.thr:
                im.save(os.path.splitext(a.out)[0] + "_frame.jpg", quality=90)
                if a.guest_dump:                               # quick: one record for the host base, then the dump
                    miss, pres = miss[:1], []
                hits, nb, dt = scan(pid, miss + pres, stop_rec=bool(a.guest_dump))
                res = {"proc": a.proc, "pid": pid, "t": round(time.time() - t0, 1), "score": round(s, 4), "scanned_mb": nb >> 20,
                       "scan_s": round(dt, 1),
                       "missing": {k: hits[k] for k in (f"{p[0]},{p[1]}" for p in miss)},
                       "present": {k: hits[k] for k in (f"{p[0]},{p[1]}" for p in pres)}}
                for k in res["missing"]:                       # placement record: header word 2 == 1, x right after
                    rec = [x for x in res["missing"][k] if x["dz"] == 8 and x["ctx"][16:24] == "00000001"]
                    if rec:
                        host = int(rec[0]["host"], 16)
                        lo, n, rb, rs = dump(pid, host, a.dump_size, os.path.splitext(a.out)[0] + "_dump.bin")
                        res["dump"] = {"key": k, "record_host": hex(host), "start_host": hex(lo), "bytes": n,
                                       "region_base": hex(rb), "region_size": rs}
                        if a.guest_dump:
                            d = open(os.path.splitext(a.out)[0] + "_dump.bin", "rb").read()
                            hdr = host - 16 - lo                   # record header (w0) is 16 bytes before x
                            selfp = struct.unpack_from(">I", d, hdr + 0xB4)[0]
                            hb = host - 16 - selfp
                            t1 = time.time()       # base is checked afterwards: the ELF code range must match RPCS3's
                            res["guest_dump"] = {"host_base": hex(hb), "record_guest": hex(selfp),
                                                 "ranges": guest_dump(pid, hb, a.guest_dump, os.path.dirname(os.path.abspath(a.out))),
                                                 "dump_s": round(time.time() - t1, 1)}
                        break
                json.dump(res, open(a.out, "w"), indent=1)
                print(json.dumps({"scanned_mb": res["scanned_mb"], "scan_s": res["scan_s"],
                                  "missing_hits": {k: len(v) for k, v in res["missing"].items()},
                                  "present_hits": {k: len(v) for k, v in res["present"].items()}}))
                return
        time.sleep(0.2)
    print(json.dumps({"error": "no match", "best": round(best, 4), "pid": pid}))


if __name__ == "__main__":
    main()
