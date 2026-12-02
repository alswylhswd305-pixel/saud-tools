"""Lifter regression: discover_jump_tables of two ppu_lifter.py versions over a whole PPU ELF (read-only).

  python tests/lifter_jt_regression.py ELF [--old ps3recomp/tools/ppu_lifter.py.bak_saud_20261202_jtalias]
                                           [--new ps3recomp/tools/ppu_lifter.py]

Prints dispatchers / case targets per version and every dispatcher whose decoded table differs, with the number of
OLD cases the new version no longer finds (must be 0: a lifter fix may add cases, never drop them).
Exit 1 if any old case was lost. Results 2026-12-02 (jump-table bound fix):
  Strikeforce (BLUS30471) EBOOT.elf: 307 dispatchers, 2390 cases, identical (0 differ)
  Sengoku Musou 3 Z (BLJM60313):     167 dispatchers, 1539 -> 2230 cases; only bctr 0x322140 differs (257 -> 948), 0 lost
"""
import argparse, importlib.util, os, struct, sys
from importlib.machinery import SourceFileLoader

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "ps3recomp", "tools")


def load(path, name):
    ld = SourceFileLoader(name, path)
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, ld))
    ld.exec_module(m)
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("elf")
    ap.add_argument("--old", default=os.path.join(TOOLS, "ppu_lifter.py.bak_saud_20261202_jtalias"))
    ap.add_argument("--new", default=os.path.join(TOOLS, "ppu_lifter.py"))
    a = ap.parse_args()
    sys.path.insert(0, TOOLS)
    import ppu_disasm
    d = open(a.elf, "rb").read()
    phoff = struct.unpack(">Q", d[0x20:0x28])[0]; phnum = struct.unpack(">H", d[0x38:0x3a])[0]
    segs = []
    for i in range(phnum):
        t, fl, off, va, pa, fs, ms, al = struct.unpack(">IIQQQQQQ", d[phoff + i * 56:phoff + (i + 1) * 56])
        if t == 1:
            segs.append((off, va, fs, fl))

    def rd(x):
        for off, v, fs, _ in segs:
            if v <= x < v + fs - 3:
                return struct.unpack(">I", d[off + x - v:off + x - v + 4])[0]
        return None
    toc = rd(struct.unpack(">Q", d[0x18:0x20])[0] + 4)
    text = [s for s in segs if s[3] & 1][0]
    lo, hi = text[1], text[1] + text[2]
    insns = [ppu_disasm.decode(rd(x) or 0, x) for x in range(lo, hi, 4)]
    print(f"{a.elf}: text 0x{lo:X}-0x{hi:X} ({len(insns)} insns), toc 0x{toc:X}")
    old = load(a.old, "lifter_old").discover_jump_tables(insns, rd, [toc], lo, hi)
    new = load(a.new, "lifter_new").discover_jump_tables(insns, rd, [toc], lo, hi)
    print(f"old: {len(old)} dispatchers, {sum(len(v) for v in old.values())} cases")
    print(f"new: {len(new)} dispatchers, {sum(len(v) for v in new.values())} cases")
    lost_total = 0
    diff = [k for k in sorted(set(old) | set(new)) if old.get(k) != new.get(k)]
    for k in diff:
        o, n = old.get(k, []), new.get(k, [])
        lost = [x for x in o if x not in n]
        lost_total += len(lost)
        print(f"  bctr 0x{k:X}: old {len(o)} -> new {len(n)} cases; old cases lost: {len(lost)}")
    print(f"dispatchers that differ: {len(diff)}; old cases lost: {lost_total}")
    return 1 if lost_total else 0


if __name__ == "__main__":
    sys.exit(main())
