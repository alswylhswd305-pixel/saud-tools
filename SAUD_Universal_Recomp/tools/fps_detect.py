#!/usr/bin/env python3
"""SAUD FPS system -- static frame-pacing detector (DRAFT, read-only).

Game-agnostic: reads a decrypted PS3 EBOOT ELF (PPC64 big-endian) and reports
what paces the frame loop, without changing anything:

  * cellGcm flip / vblank imports and the constant arguments passed to them
    (e.g. `li r3,2` -> cellGcmSetFlipMode(2) = VSYNC flip mode)
  * small backward loops that poll a vblank count, the flip time, the system
    time or the timebase (vblank-count waits, time-based limiters)
  * sys_timer_usleep / sys_ppu_thread_yield / lv2 sleep syscalls
  * float/double time-step constants (1/15, 1/30, 1/60 ...) and the code that
    loads them, with the instructions around each load (clamp vs. step)
  * mftb (timebase) readers and sys_time_get_system_time callers
  * an overall classification: present limiter / variable-dt / fixed-step

Clean-room: no third-party emulator code. Licensed AGPL-3.0-or-later or under the commercial licence (see LICENSE and COMMERCIAL-LICENSE.md in the repo root). Never writes to the ELF.
Usage: python fps_detect.py EBOOT.elf [--funcs ppu_recomp.h] [--nids ppu_hle_nids.cpp]
                            [--json out.json] [--md out.md]
"""
import argparse, bisect, hashlib, json, math, re, struct, sys
from collections import defaultdict

NID_SUFFIX = bytes([0x67, 0x59, 0x65, 0x99, 0x04, 0x25, 0x04, 0x90,
                    0x56, 0x64, 0x27, 0x49, 0x94, 0x89, 0x74, 0x1A])


def nid_of(name):
    return struct.unpack("<I", hashlib.sha1(name.encode() + NID_SUFFIX).digest()[:4])[0]


# Imports that can pace a frame, by role.
PACING_IMPORTS = {
    "cellGcmSetFlipMode": "flip_mode", "cellGcmSetFlip": "flip", "cellGcmSetFlipCommand": "flip",
    "_cellGcmSetFlipCommand": "flip", "cellGcmSetFlipCommandWithWaitLabel": "flip",
    "_cellGcmSetFlipCommandWithWaitLabel": "flip", "cellGcmSetFlipImmediate": "flip",
    "cellGcmSetWaitFlip": "wait_flip", "cellGcmSetWaitFlipUnsafe": "wait_flip",
    "cellGcmGetFlipStatus": "flip_poll", "cellGcmResetFlipStatus": "flip_poll",
    "cellGcmGetLastFlipTime": "time_source", "cellGcmGetVBlankCount": "vblank_count",
    "cellGcmSetVBlankHandler": "vblank_handler", "cellGcmSetFlipHandler": "flip_handler",
    "cellGcmSetVBlankFrequency": "vblank_freq", "cellGcmSetSecondVFrequency": "vblank_freq",
    "cellVideoOutConfigure": "video_cfg", "cellRescSetWaitFlip": "wait_flip",
    "cellRescSetFlipHandler": "flip_handler", "cellRescSetVBlankHandler": "vblank_handler",
    "cellRescGetLastFlipTime": "time_source", "cellRescSetConvertAndFlip": "flip",
    "sys_time_get_system_time": "time_source", "sys_time_get_current_time": "time_source",
    "sys_time_get_timebase_frequency": "time_freq", "sys_timer_usleep": "sleep",
    "sys_timer_sleep": "sleep", "sys_ppu_thread_yield": "yield",
    "cellSysutilCheckCallback": "sysutil",
}
# lv2 syscalls that pace or read time.
PACING_SYSCALLS = {141: "sys_timer_usleep", 142: "sys_timer_sleep", 145: "sys_time_get_current_time",
                   146: "sys_time_get_system_time", 147: "sys_time_get_timebase_frequency",
                   43: "sys_ppu_thread_yield"}
TIME_ROLES = {"time_source", "vblank_count", "flip_poll", "sleep", "yield"}

# Candidate time-step constants: reciprocals of common rates.
STEP_RATES = [10, 15, 20, 24, 25, 30, 50, 60, 120, 144]
FLIP_MODE_NAMES = {1: "HSYNC (flip without vsync, may tear)", 2: "VSYNC (flip on vblank)",
                   3: "HSYNC_AND_BREAK_THE_RULES"}


def float_patterns():
    out = {}
    for hz in STEP_RATES:
        v = 1.0 / hz
        b = struct.unpack(">I", struct.pack(">f", v))[0]
        for d in (-1, 0, 1):
            out[("f32", b + d)] = hz
    return out


def double_patterns():
    out = {}
    for hz in STEP_RATES:
        b = struct.unpack(">Q", struct.pack(">d", 1.0 / hz))[0]
        for d in (-1, 0, 1):
            out[b + d] = hz
    return out


# --------------------------------------------------------------------------- ELF
class Image:
    """Loaded PT_LOAD segments. segs: list of (vaddr, bytes, flags)."""

    def __init__(self, segs, entry=0, toc=None, phdrs=None, file_offsets=None):
        self.segs = sorted(segs, key=lambda s: s[0])
        self.entry, self.toc = entry, toc
        self.phdrs = phdrs or []
        self.file_offsets = file_offsets or {}   # vaddr -> file offset of segment

    def seg_of(self, a):
        for va, b, fl in self.segs:
            if va <= a < va + len(b):
                return va, b, fl
        return None

    def u32(self, a):
        s = self.seg_of(a)
        if not s or a + 4 > s[0] + len(s[1]):
            return None
        return struct.unpack_from(">I", s[1], a - s[0])[0]

    def u64(self, a):
        hi, lo = self.u32(a), self.u32(a + 4)
        return None if hi is None or lo is None else (hi << 32) | lo

    def file_offset(self, a):
        for va, off in self.file_offsets.items():
            s = self.seg_of(va)
            if s and va <= a < va + len(s[1]):
                return off + (a - va)
        return None

    def text_segs(self):
        return [s for s in self.segs if s[2] & 1]


def load_elf(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 2:
        raise ValueError("not an ELF64 big-endian file (decrypt the SELF first)")
    entry, phoff = struct.unpack_from(">QQ", data, 0x18)
    phentsize, phnum = struct.unpack_from(">HH", data, 0x36)
    segs, phdrs, offs = [], [], {}
    for i in range(phnum):
        p_type, p_flags, p_off, p_va, _pa, p_fsz, p_msz, _al = struct.unpack_from(
            ">IIQQQQQQ", data, phoff + i * phentsize)
        phdrs.append((p_type, p_flags, p_off, p_va, p_fsz, p_msz))
        if p_type == 1 and p_msz:
            b = data[p_off:p_off + p_fsz] + bytes(max(0, p_msz - p_fsz))
            segs.append((p_va, b, p_flags))
            offs[p_va] = p_off
    img = Image(segs, entry, None, phdrs, offs)
    # Entry is an OPD {u32 func, u32 toc} on PS3 (32-bit pointers in a 64-bit ELF).
    f, t = img.u32(entry), img.u32(entry + 4)
    if f is not None and t is not None:
        img.toc = t
    return img


def parse_imports(img):
    """slot address -> (module, nid). Uses the PRX info program header (type 0x60000002)."""
    slots = {}
    info = [p for p in img.phdrs if p[0] == 0x60000002]
    if not info:
        return slots
    va = info[0][3]
    stub_start, stub_end = img.u32(va + 24), img.u32(va + 28)
    if stub_start is None:
        return slots
    a = stub_start
    while a < stub_end:
        hdr = img.u32(a)
        size = (hdr >> 24) & 0xFF or 0x2C
        nfunc = img.u32(a + 4) & 0xFFFF   # u16 version, u16 attr, u16 num_func
        mod_ptr, nid_tab, stub_tab = img.u32(a + 16), img.u32(a + 20), img.u32(a + 24)
        mod = read_cstr(img, mod_ptr)
        for i in range(nfunc):
            nid, slot = img.u32(nid_tab + 4 * i), img.u32(stub_tab + 4 * i)
            if nid is not None and slot is not None:
                slots[slot] = (mod, nid)
        a += size
    return slots


def read_cstr(img, a, n=64):
    out = bytearray()
    for i in range(n):
        s = img.seg_of(a + i)
        if not s:
            break
        c = s[1][a + i - s[0]]
        if not c:
            break
        out.append(c)
    return out.decode("latin-1")


def nid_names(extra_cpp=None):
    names = {nid_of(n): n for n in list(PACING_IMPORTS) + list(PACING_SYSCALLS.values())}
    if extra_cpp:
        try:
            with open(extra_cpp, encoding="utf-8", errors="replace") as f:
                txt = f.read()
            for m in re.finditer(r'ps3_hle_register\(0x([0-9A-Fa-f]{8})u?,\s*"([^"]+)"', txt):
                names.setdefault(int(m.group(1), 16), m.group(2))
        except OSError:
            pass
    return names


# --------------------------------------------------------------------------- PPC decode
def sx16(v):
    return v - 0x10000 if v & 0x8000 else v


def branch_target(pc, w):
    op = w >> 26
    if op == 18:
        li = w & 0x03FFFFFC
        if li & 0x02000000:
            li -= 0x04000000
        return (li if w & 2 else pc + li) & 0xFFFFFFFF
    if op == 16:
        bd = w & 0xFFFC
        if bd & 0x8000:
            bd -= 0x10000
        return (bd if w & 2 else pc + bd) & 0xFFFFFFFF
    return None


LOAD_OPS = {32: "lwz", 33: "lwzu", 34: "lbz", 40: "lhz", 42: "lha", 48: "lfs", 49: "lfsu",
            50: "lfd", 51: "lfdu"}
STORE_OPS = {36: "stw", 37: "stwu", 38: "stb", 44: "sth", 52: "stfs", 53: "stfsu", 54: "stfd"}
FP_OPS_59 = {18: "fdivs", 20: "fsubs", 21: "fadds", 25: "fmuls", 28: "fmsubs", 29: "fmadds"}
FP_OPS_63 = {18: "fdiv", 20: "fsub", 21: "fadd", 23: "fsel", 25: "fmul", 29: "fmadd"}
FP_OPS_63X = {0: "fcmpu", 32: "fcmpo", 12: "frsp", 72: "fmr", 15: "fctiwz"}


def mnemonic(w):
    op = w >> 26
    if w == 0x44000002:
        return "sc"
    if w == 0x4E800020:
        return "blr"
    if w == 0x4E800420:
        return "bctr"
    if op == 18:
        return "bl" if w & 1 else "b"
    if op == 16:
        return "bcl" if w & 1 else "bc"
    if op == 14:
        return "li" if not (w >> 16) & 31 else "addi"
    if op == 15:
        return "lis" if not (w >> 16) & 31 else "addis"
    if op in LOAD_OPS:
        return LOAD_OPS[op]
    if op in STORE_OPS:
        return STORE_OPS[op]
    if op == 58:
        return "ld"
    if op == 62:
        return "std"
    if op in (10, 11):
        return "cmpli" if op == 10 else "cmpi"
    if op == 59:
        return FP_OPS_59.get((w >> 1) & 31, "fp59")
    if op == 63:
        xo5 = (w >> 1) & 31
        if xo5 in FP_OPS_63 and xo5 >= 18:
            return FP_OPS_63[xo5]
        return FP_OPS_63X.get((w >> 1) & 0x3FF, "fp63")
    if op == 31:
        xo = (w >> 1) & 0x3FF
        if xo == 371:
            return "mftb"
        if xo == 339 and (((w >> 16) & 31) | (((w >> 11) & 31) << 5)) in (268, 269):
            return "mftb"
        if xo == 0:
            return "cmp"
        if xo == 32:
            return "cmpl"
        if xo == 444:
            return "or"
        if xo == 40:
            return "subf"
        if xo == 266:
            return "add"
        return "x31"
    return "op%d" % op


class Sweep:
    """Linear sweep of executable segments with tiny constant propagation."""

    def __init__(self, img, slots, names):
        self.img, self.slots, self.names = img, slots, names
        self.calls = []        # (pc, target, args{r3,r4,r5})
        self.syscalls = []     # (pc, number)
        self.mftb = []         # pc
        self.refs = defaultdict(list)   # data address -> [(pc, mnemonic, reg)]
        self.backloops = []    # (start, end)
        self._tramp = {}

    def trampoline(self, t):
        """If t is an import call stub, return (module, nid, name)."""
        if t in self._tramp:
            return self._tramp[t]
        if t in self.slots:      # stub table points straight at the call stub (common PS3 layout)
            mod, nid = self.slots[t]
            self._tramp[t] = (mod, nid, self.names.get(nid, "nid_%08X" % nid))
            return self._tramp[t]
        c, res = {}, None
        for i in range(10):
            w = self.img.u32(t + 4 * i)
            if w is None:
                break
            op, rd, ra = w >> 26, (w >> 21) & 31, (w >> 16) & 31
            if op == 14:
                c[rd] = sx16(w & 0xFFFF) + (c.get(ra, 0) if ra else 0)
            elif op == 15:
                c[rd] = (sx16(w & 0xFFFF) << 16) + (c.get(ra, 0) if ra else 0)
            elif op == 25 and rd in c:
                c[ra] = c[rd] | ((w & 0xFFFF) << 16)
            elif op == 24 and rd in c:
                c[ra] = c[rd] | (w & 0xFFFF)
            elif op == 32 and ra in c:
                a = (c[ra] + sx16(w & 0xFFFF)) & 0xFFFFFFFF
                if a in self.slots:
                    mod, nid = self.slots[a]
                    res = (mod, nid, self.names.get(nid, "nid_%08X" % nid))
                    break
                c.pop(rd, None)
            elif w in (0x4E800020, 0x4E800420) or op == 18:
                break
        self._tramp[t] = res
        return res

    def run(self):
        img = self.img
        for va, b, _fl in img.text_segs():
            c = {}
            n = len(b) // 4
            words = struct.unpack(">%dI" % n, b[:n * 4])
            for i, w in enumerate(words):
                pc = va + 4 * i
                op, rd, ra = w >> 26, (w >> 21) & 31, (w >> 16) & 31
                if op == 14:
                    if ra == 0:
                        c[rd] = sx16(w & 0xFFFF)
                    elif ra in c:
                        c[rd] = c[ra] + sx16(w & 0xFFFF)
                    elif ra == 2 and img.toc is not None:
                        c[rd] = img.toc + sx16(w & 0xFFFF)
                    else:
                        c.pop(rd, None)
                elif op == 15:
                    if ra == 0:
                        c[rd] = sx16(w & 0xFFFF) << 16
                    elif ra in c:
                        c[rd] = c[ra] + (sx16(w & 0xFFFF) << 16)
                    else:
                        c.pop(rd, None)
                elif op in (24, 25):
                    sh = 16 if op == 25 else 0
                    if rd in c:
                        c[ra] = c[rd] | ((w & 0xFFFF) << sh)
                    else:
                        c.pop(ra, None)
                elif op in LOAD_OPS or op in STORE_OPS or op in (58, 62):
                    d = sx16(w & 0xFFFC) if op in (58, 62) else sx16(w & 0xFFFF)
                    base = None
                    if ra == 0:
                        base = 0
                    elif ra in c:
                        base = c[ra]
                    elif ra == 2 and img.toc is not None:
                        base = img.toc
                    if base is not None:
                        a = (base + d) & 0xFFFFFFFF
                        self.refs[a].append((pc, mnemonic(w), rd))
                        if op == 32:
                            v = img.u32(a)
                            if v is not None and ra == 2:
                                c[rd] = v      # TOC entry: a pointer constant
                            else:
                                c.pop(rd, None)
                            continue
                    if op in (32, 33, 34, 40, 42, 58):
                        c.pop(rd, None)
                    if op in (33, 49, 51, 37, 53):
                        c.pop(ra, None)
                elif op == 31:
                    xo = (w >> 1) & 0x3FF
                    rb = (w >> 11) & 31
                    if xo == 444:          # or / mr
                        if rd == rb and rd in c:
                            c[ra] = c[rd]
                        else:
                            c.pop(ra, None)
                    elif mnemonic(w) == "mftb":
                        self.mftb.append(pc)
                        c.pop(rd, None)
                    else:
                        c.pop(rd, None)
                        c.pop(ra, None)
                elif w == 0x44000002:
                    self.syscalls.append((pc, c.get(11)))
                    c = {}
                elif op == 18:
                    t = branch_target(pc, w)
                    if w & 1:
                        self.calls.append((pc, t, {r: c[r] for r in (3, 4, 5) if r in c}))
                        for r in (0, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12):
                            c.pop(r, None)
                    else:
                        if t < pc and pc - t <= 0x200:
                            self.backloops.append((t, pc))
                        c = {}
                elif op == 16:
                    t = branch_target(pc, w)
                    if t is not None and t < pc and pc - t <= 0x200:
                        self.backloops.append((t, pc))
                elif w in (0x4E800020, 0x4E800420):
                    c = {}
                elif op in (59, 63, 10, 11):
                    pass
                elif op in (20, 21, 23, 26, 27, 28, 29, 30):   # rotates / logical immediates: dest is rA
                    c.pop(ra, None)
                else:
                    c.pop(rd, None)
        return self


# --------------------------------------------------------------------------- analysis
def load_funcs(path):
    if not path:
        return []
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            txt = f.read()
    except OSError:
        return []
    return sorted({int(m, 16) for m in re.findall(r"\bvoid func_([0-9A-Fa-f]{8})\(", txt)})


def func_of(funcs, pc):
    i = bisect.bisect_right(funcs, pc) - 1
    return funcs[i] if i >= 0 else None


def window(img, pc, before=6, after=8):
    out = []
    for k in range(-before, after + 1):
        w = img.u32(pc + 4 * k)
        if w is not None:
            out.append((pc + 4 * k, w, mnemonic(w)))
    return out


def classify_step_use(img, pc, reg):
    """Look at the FP instructions right after a constant load: clamp, scale or accumulate."""
    uses = []
    for k in range(1, 12):
        w = img.u32(pc + 4 * k)
        if w is None:
            break
        m = mnemonic(w)
        if m.startswith("f") and m not in ("fp59", "fp63"):
            fa, fb, fcr = (w >> 16) & 31, (w >> 11) & 31, (w >> 6) & 31
            if reg in (fa, fb, fcr):
                uses.append(m)
        if m in ("blr", "bctr", "b"):
            break
    if any(u in ("fcmpu", "fcmpo", "fsel") for u in uses):
        return "clamp_or_compare", uses
    if any(u in ("fmuls", "fmul", "fmadds", "fmadd", "fdivs", "fdiv") for u in uses):
        return "scale", uses
    if any(u in ("fadds", "fadd", "fsubs", "fsub") for u in uses):
        return "accumulate", uses
    return "load_only", uses


def analyze(img, slots, names, funcs=None, known_patches=None):
    funcs = funcs or []
    sw = Sweep(img, slots, names).run()
    rep = {"entry": img.entry, "toc": img.toc, "imports": len(slots), "findings": [],
           "constants": [], "loops": [], "time_readers": {}, "classification": {}}

    # import call sites, plus one level of thin wrappers
    imp_calls = defaultdict(list)
    tramp_of = {}
    for pc, t, args in sw.calls:
        tr = sw.trampoline(t)
        if tr:
            tramp_of[t] = tr
            imp_calls[tr[2]].append((pc, args, None))
    wrappers = {}
    if funcs:
        fset = set(funcs)
        for pc, t, args in sw.calls:
            if t in tramp_of:
                f = func_of(funcs, pc)
                if f is not None and pc - f <= 0x40 and tramp_of[t][2] in PACING_IMPORTS:
                    wrappers[f] = tramp_of[t][2]
        for pc, t, args in sw.calls:
            if t in wrappers and t not in tramp_of:
                imp_calls[wrappers[t]].append((pc, args, t))

    for name, sites in sorted(imp_calls.items()):
        role = PACING_IMPORTS.get(name)
        if not role:
            continue
        for pc, args, via in sites:
            f = {"kind": "import_call", "import": name, "role": role, "pc": pc,
                 "func": func_of(funcs, pc), "via_wrapper": via, "args": args,
                 "file_offset": img.file_offset(pc)}
            if role == "flip_mode" and 3 in args:
                f["flip_mode"] = FLIP_MODE_NAMES.get(args[3], "unknown(%d)" % args[3])
                arg_pc = find_li(img, pc, 3)
                if arg_pc is not None:
                    f["arg_insn_pc"] = arg_pc
                    f["arg_insn_file_offset"] = img.file_offset(arg_pc)
                    f["arg_insn"] = "%08X" % img.u32(arg_pc)
            rep["findings"].append(f)

    for pc, num in sw.syscalls:
        if num in PACING_SYSCALLS:
            rep["findings"].append({"kind": "syscall", "syscall": num, "name": PACING_SYSCALLS[num],
                                    "role": PACING_IMPORTS.get(PACING_SYSCALLS[num], "time_source"),
                                    "pc": pc, "func": func_of(funcs, pc), "file_offset": img.file_offset(pc)})

    # time readers per function
    tr_funcs = defaultdict(set)
    for pc in sw.mftb:
        tr_funcs[func_of(funcs, pc)].add("mftb")
    for f in rep["findings"]:
        if f["role"] in ("time_source", "vblank_count"):
            tr_funcs[f["func"]].add(f.get("import") or f.get("name"))
    rep["time_readers"] = {("%08X" % k if k is not None else "?"): sorted(v) for k, v in tr_funcs.items()}
    rep["mftb_sites"] = len(sw.mftb)

    # wait loops: a short backward loop containing a time / vblank / flip poll or mftb
    poll_pcs = {}
    for f in rep["findings"]:
        if f["role"] in TIME_ROLES or f["role"] == "flip_poll":
            poll_pcs[f["pc"]] = f.get("import") or f.get("name")
    for pc in sw.mftb:
        poll_pcs[pc] = "mftb"
    poll_sorted = sorted(poll_pcs)
    seen = set()
    for a, b in sw.backloops:
        i = bisect.bisect_left(poll_sorted, a)
        inside = []
        while i < len(poll_sorted) and poll_sorted[i] <= b:
            inside.append(poll_pcs[poll_sorted[i]])
            i += 1
        if inside and (a, b) not in seen:
            seen.add((a, b))
            kind = ("vblank_wait" if "cellGcmGetVBlankCount" in inside else
                    "sleep_limiter" if any(x in ("sys_timer_usleep", "sys_timer_sleep") for x in inside) else
                    "flip_wait" if any("Flip" in x for x in inside) else
                    "time_spin")
            rep["loops"].append({"start": a, "end": b, "func": func_of(funcs, a), "polls": inside, "kind": kind})

    # time-step constants and their loads
    fpat, dpat = float_patterns(), double_patterns()
    for va, b, fl in img.segs:
        if fl & 1:
            continue
        for off in range(0, len(b) - 3, 4):
            v = struct.unpack_from(">I", b, off)[0]
            a = va + off
            hz, typ = fpat.get(("f32", v)), "f32"
            if hz is None and off + 8 <= len(b):
                q = struct.unpack_from(">Q", b, off)[0]
                if q in dpat:
                    hz, typ = dpat[q], "f64"
            if hz is None:
                continue
            loads = [r for r in sw.refs.get(a, []) if r[1] in ("lfs", "lfsu", "lfd", "lfdu")]
            stores = [r for r in sw.refs.get(a, []) if r[1].startswith("st")]
            if not loads and not stores:
                continue
            uses = []
            for pc, m, reg in loads:
                kind, ops = classify_step_use(img, pc, reg)
                uses.append({"pc": pc, "func": func_of(funcs, pc), "use": kind, "ops": ops})
            value = struct.unpack(">f", struct.pack(">I", v))[0] if typ == "f32" else 1.0 / hz
            rep["constants"].append({"addr": a, "type": typ, "value": value, "rate_hz": hz,
                                     "seg_writable": bool(fl & 2), "loads": uses,
                                     "stores": [{"pc": s[0], "func": func_of(funcs, s[0])} for s in stores]})

    # Unreferenced step constants right next to a referenced clamp are usually the same table read
    # through a base register the linear sweep lost (inFamous: 1/30 at 0x007616C0 beside 1/15).
    known = {c["addr"] for c in rep["constants"]}
    for c in list(rep["constants"]):
        if not any(u["use"] == "clamp_or_compare" for u in c["loads"]):
            continue
        for off in range(-16, 20, 4):
            a = c["addr"] + off
            if a in known:
                continue
            v = img.u32(a)
            hz = fpat.get(("f32", v)) if v is not None else None
            if hz:
                known.add(a)
                rep["constants"].append({"addr": a, "type": "f32", "rate_hz": hz,
                                         "value": struct.unpack(">f", struct.pack(">I", v))[0],
                                         "seg_writable": c["seg_writable"], "loads": [], "stores": [],
                                         "sibling_of": c["addr"]})
    rep["constants"].sort(key=lambda c: c["addr"])
    # dt clocks: one function that reads a time source AND clamps against a step constant
    timefuncs = {f for f, v in tr_funcs.items() if f is not None}
    rep["dt_clocks"] = []
    for c in rep["constants"]:
        for u in c["loads"]:
            if u["use"] == "clamp_or_compare" and u["func"] in timefuncs:
                sib = [x for x in rep["constants"] if x.get("sibling_of") == c["addr"]]
                rep["dt_clocks"].append({"func": u["func"], "clamp_addr": c["addr"], "clamp_hz": c["rate_hz"],
                                         "load_pc": u["pc"], "sources": sorted(tr_funcs[u["func"]]),
                                         "alternates": [{"addr": x["addr"], "hz": x["rate_hz"]} for x in sib]})
    rep["classification"] = classify(rep)
    rep["patch_candidates"] = patch_candidates(img, rep)
    return rep, sw


def find_li(img, call_pc, reg, back=12):
    for k in range(1, back + 1):
        w = img.u32(call_pc - 4 * k)
        if w is None:
            return None
        if w >> 26 == 14 and (w >> 21) & 31 == reg and not (w >> 16) & 31:
            return call_pc - 4 * k
        if mnemonic(w) in ("b", "bl", "blr", "bctr"):
            return None
    return None


def classify(rep):
    """Decide what kind of pacing the title uses. Heuristic; needs a runtime speed check."""
    roles = defaultdict(int)
    for f in rep["findings"]:
        roles[f["role"]] += 1
    clamps = [c for c in rep["constants"] if any(u["use"] == "clamp_or_compare" for u in c["loads"])]
    steps = [c for c in rep["constants"] if any(u["use"] == "accumulate" for u in c["loads"])]
    flip_modes = sorted({f["args"].get(3) for f in rep["findings"] if f["role"] == "flip_mode" and 3 in f["args"]})
    vwait = [l for l in rep["loops"] if l["kind"] == "vblank_wait"]
    sleeps = [l for l in rep["loops"] if l["kind"] == "sleep_limiter"]
    time_src = roles["time_source"] + rep.get("mftb_sites", 0)
    evidence, caps = [], []
    if 2 in flip_modes:
        caps.append({"cap": "flip_mode_vsync", "type": "present_limiter", "unlock_safe": "likely",
                     "note": "cellGcmSetFlipMode(VSYNC): flips wait for a vblank. With a host-synthesised "
                             "vblank this caps at the vblank rate (60 Hz) or a divisor of it."})
    if vwait:
        caps.append({"cap": "vblank_count_wait", "type": "present_limiter", "unlock_safe": "if_variable_dt",
                     "where": sorted({l["func"] for l in vwait if l["func"] is not None})})
    if sleeps:
        caps.append({"cap": "sleep_loop", "type": "time_limiter_or_thread_poll", "unlock_safe": "if_variable_dt",
                     "where": sorted({l["func"] for l in sleeps if l["func"] is not None}),
                     "note": "usleep inside a loop: a frame limiter OR a worker thread polling; "
                             "only the one on the frame path (see runtime samples) is a cap"})
    if clamps:
        evidence.append("max-dt clamp constant(s) at %s: the title measures a frame delta and clamps it, "
                        "which is the signature of a variable time step"
                        % ", ".join("0x%08X(1/%d)" % (c["addr"], c["rate_hz"]) for c in clamps[:6]))
    if steps:
        evidence.append("additive step constant(s) at %s: possible fixed step or accumulator"
                        % ", ".join("0x%08X(1/%d)" % (c["addr"], c["rate_hz"]) for c in steps[:6]))
    if time_src:
        evidence.append("%d time-source sites (mftb / system time / flip time)" % time_src)
    if rep.get("dt_clocks"):
        evidence.append("dt clock(s): %s (time source read + clamp in the same function)" % ", ".join(
            "%s clamps to 1/%d" % (fmt_addr(k["func"]), k["clamp_hz"]) for k in rep["dt_clocks"]))
    if (clamps and time_src) or rep.get("dt_clocks"):
        model = "variable_dt"
    elif steps and not time_src:
        model = "fixed_step"
    elif steps and clamps:
        model = "mixed"
    else:
        model = "unknown"
    return {"timestep_model": model, "caps": caps, "evidence": evidence, "flip_modes": flip_modes,
            "advice": {
                "variable_dt": "Unlock the present cap; game speed follows the measured dt. Keep the runtime "
                               "speed check on: some subsystems may still assume a fixed rate.",
                "fixed_step": "Do not unlock: more frames = faster game. Keep logic at its rate and add "
                              "presented frames by interpolation / frame generation.",
                "mixed": "Unlock only with the speed check active and per-subsystem confirmation.",
                "unknown": "Not enough evidence; measure at runtime before unlocking."}[model]}


def patch_candidates(img, rep):
    """Proposed (NOT applied) byte patches. The engine applies them only when opted in."""
    out = []
    for f in rep["findings"]:
        if f["role"] == "flip_mode" and f.get("args", {}).get(3) == 2 and "arg_insn_pc" in f:
            pc = f["arg_insn_pc"]
            old = img.u32(pc)
            out.append({"kind": "flip_mode_vsync_to_hsync", "pc": pc, "file_offset": img.file_offset(pc),
                        "old": "%08X" % old, "new": "%08X" % ((old & 0xFFFF0000) | 1),
                        "risk": "tearing; does not change game speed by itself", "enabled": False})
    return out


def fmt_addr(a):
    return "-" if a is None else "0x%08X" % a


def to_markdown(rep, title="EBOOT"):
    L = ["# FPS detector report: %s" % title, "",
         "Entry %s, TOC %s, %d imported functions, %d mftb sites." %
         (fmt_addr(rep["entry"]), fmt_addr(rep["toc"]), rep["imports"], rep.get("mftb_sites", 0)), "",
         "## Classification", "", "- Time-step model: **%s**" % rep["classification"]["timestep_model"],
         "- Advice: %s" % rep["classification"]["advice"]]
    for e in rep["classification"]["evidence"]:
        L.append("- Evidence: %s" % e)
    for c in rep["classification"]["caps"]:
        L.append("- Cap: %s (%s), unlock safe: %s%s" % (c["cap"], c["type"], c["unlock_safe"],
                 "; in %d function(s)" % len(c["where"]) if isinstance(c.get("where"), list) else ""))
    L += ["", "## dt clocks (time read + clamp in one function)", ""]
    for k in rep.get("dt_clocks", []):
        L.append("- %s: reads %s, clamps with 1/%d at %s (load at %s)%s" % (
            fmt_addr(k["func"]), ", ".join(k["sources"]), k["clamp_hz"], fmt_addr(k["clamp_addr"]),
            fmt_addr(k["load_pc"]), "; alternate step(s) next to it: " + ", ".join(
                "1/%d at %s" % (x["hz"], fmt_addr(x["addr"])) for x in k["alternates"]) if k["alternates"] else ""))
    L += ["", "## Pacing imports and syscalls", "", "| pc | file off | func | call | role | args |", "|---|---|---|---|---|---|"]
    for f in rep["findings"]:
        L.append("| %s | %s | %s | %s%s | %s | %s |" % (
            fmt_addr(f["pc"]), fmt_addr(f.get("file_offset")), fmt_addr(f.get("func")),
            f.get("import") or f.get("name"), " (via %s)" % fmt_addr(f["via_wrapper"]) if f.get("via_wrapper") else "",
            f["role"], ", ".join("r%d=%d" % kv for kv in sorted(f.get("args", {}).items()))))
    L += ["", "## Wait loops", "", "| start | end | func | kind | polls |", "|---|---|---|---|---|"]
    for l in rep["loops"]:
        L.append("| %s | %s | %s | %s | %s |" % (fmt_addr(l["start"]), fmt_addr(l["end"]), fmt_addr(l["func"]),
                                                 l["kind"], ", ".join(l["polls"])))
    L += ["", "## Time-step constants with code references", "",
          "| addr | type | value | 1/Hz | writable seg | loads (pc func use) |", "|---|---|---|---|---|---|"]
    for c in rep["constants"]:
        L.append("| %s | %s | %.6f | %d | %s | %s |" % (
            fmt_addr(c["addr"]), c["type"], c["value"], c["rate_hz"], c["seg_writable"],
            "; ".join("%s %s %s" % (fmt_addr(u["pc"]), fmt_addr(u["func"]), u["use"]) for u in c["loads"][:6])
            + (" (+%d more)" % (len(c["loads"]) - 6) if len(c["loads"]) > 6 else "")
            + ("sibling of %s (base+offset access, not seen by the sweep)" % fmt_addr(c["sibling_of"])
               if c.get("sibling_of") else "")))
    L += ["", "## Patch candidates (not applied)", ""]
    for p in rep["patch_candidates"]:
        L.append("- %s at %s (file offset %s): %s -> %s; %s" % (p["kind"], fmt_addr(p["pc"]),
                 fmt_addr(p["file_offset"]), p["old"], p["new"], p["risk"]))
    return "\n".join(L) + "\n"


def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    return o


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("elf")
    ap.add_argument("--funcs", help="ppu_recomp.h (function starts)")
    ap.add_argument("--nids", help="ppu_hle_nids.cpp (NID -> name)")
    ap.add_argument("--json")
    ap.add_argument("--md")
    a = ap.parse_args(argv)
    img = load_elf(a.elf)
    rep, _ = analyze(img, parse_imports(img), nid_names(a.nids), load_funcs(a.funcs))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(jsonable(rep), f, indent=1)
    md = to_markdown(rep, a.elf)
    if a.md:
        with open(a.md, "w", encoding="utf-8") as f:
            f.write(md)
    else:
        sys.stdout.write(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())