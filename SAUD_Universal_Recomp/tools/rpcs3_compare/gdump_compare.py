"""gdump_compare.py -- compare two guest-memory dumps (memscan.py --guest-dump), ours vs RPCS3, taken in the same shot.

Blocks are named the same on both sides (elf, A..E); a guest address inside a block on one side maps to the same
offset in the same-named block on the other side, so pointers can be compared after translation.

  python gdump_compare.py OURS_DIR RPCS3_DIR [--missing "x,z;..."] [--show N] [--obj HEX_RPCS3_GUEST]

Reports:
  1. base check: how much of the ELF range is identical (code must be, if the host base was found right)
  2. how much of each block is identical (after pointer translation)
  3. every placement record (0xE0, see placement_table.py) in block E: referrers (aligned BE u32 equal to the record's
     guest address) on both sides, by block + offset; MISSING marks the positions given with --missing
  4. --obj: the 0x200 bytes around an RPCS3 guest address and the same place in ours, word by word, translated
"""
import argparse, glob, json, os, re, struct, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from placement_table import records


def load(d):
    out = {}
    for f in glob.glob(os.path.join(d, "guest_*_*.bin")):
        m = re.match(r"guest_(\w+?)_([0-9A-F]{8})\.bin$", os.path.basename(f))
        out[m.group(1)] = (int(m.group(2), 16), open(f, "rb").read())
    return out


def which(blocks, g):
    for n, (lo, b) in blocks.items():
        if lo <= g < lo + len(b):
            return n, g - lo
    return None, None


def xlate(src, dst, v):
    n, o = which(src, v)
    if n is None or n not in dst:
        return None
    return dst[n][0] + o


def referrers(blocks, targets):
    """{target: [(block, off)]} for aligned BE u32 words equal to a target."""
    t = np.array(sorted(targets), dtype=np.uint32); res = {x: [] for x in targets}
    for n, (lo, b) in blocks.items():
        a = np.frombuffer(b[: len(b) // 4 * 4], dtype=">u4")
        idx = np.nonzero(np.isin(a, t))[0]
        for i in idx:
            res[int(a[i])].append((n, int(i) * 4))
    return res


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ours"); ap.add_argument("rpcs3")
    ap.add_argument("--missing", default=""); ap.add_argument("--show", type=int, default=6)
    ap.add_argument("--obj", default="")
    a = ap.parse_args()
    O, R = load(a.ours), load(a.rpcs3)
    print("blocks ours :", {n: (hex(lo), hex(len(b))) for n, (lo, b) in sorted(O.items())})
    print("blocks rpcs3:", {n: (hex(lo), hex(len(b))) for n, (lo, b) in sorted(R.items())})

    # 1+2: identical fraction per block (raw words, and words equal after translating RPCS3 pointers into ours)
    for n in sorted(set(O) & set(R)):
        ao = np.frombuffer(O[n][1][: len(O[n][1]) // 4 * 4], dtype=">u4"); ar = np.frombuffer(R[n][1][: len(R[n][1]) // 4 * 4], dtype=">u4")
        k = min(len(ao), len(ar)); ao, ar = ao[:k], ar[:k]
        same = int(np.sum(ao == ar)); nzr = int(np.sum(ar != 0)); nzo = int(np.sum(ao != 0))
        tr = ar.astype(np.int64).copy()
        for m, (rlo, rb) in R.items():
            if m in O:
                sel = (ar >= rlo) & (ar < rlo + len(rb))
                tr[sel] = ar[sel].astype(np.int64) - rlo + O[m][0]
        same_t = int(np.sum(tr == ao))
        print(f"block {n:3s}: words {k}, nonzero ours {nzo}, rpcs3 {nzr}, identical raw {same} ({100 * same / k:.1f}%), "
              f"identical after pointer translation {same_t} ({100 * same_t / k:.1f}%)")

    # 3: placement records and their referrers
    marks = {tuple(int(float(v)) for v in m.split(",")) for m in a.missing.split(";") if m}
    recO = records(O["E"][1]); recR = records(R["E"][1])
    keyO = {(r["id"], r["pos"]): O["E"][0] + o for o, r in recO.items()}
    keyR = {(r["id"], r["pos"]): R["E"][0] + o for o, r in recR.items()}
    print(f"\nplacement records in E: ours {len(keyO)}, rpcs3 {len(keyR)}, common keys {len(set(keyO) & set(keyR))}")
    refO = referrers(O, set(keyO.values())); refR = referrers(R, set(keyR.values()))
    rows = []
    for k in sorted(set(keyO) & set(keyR), key=lambda k: keyR[k]):
        go, gr = keyO[k], keyR[k]
        fo = [(n, off) for n, off in refO[go] if not (n == "E" and off == go - O["E"][0] + 0xB4)]   # drop the self-pointer
        fr = [(n, off) for n, off in refR[gr] if not (n == "E" and off == gr - R["E"][0] + 0xB4)]
        mk = "MISSING" if (k[1][0], k[1][2]) in marks else ""
        rows.append((k, go, gr, fo, fr, mk))
    def fmt(lst):
        return " ".join(f"{n}+{off:X}" for n, off in lst[: a.show]) + (" ..." if len(lst) > a.show else "")
    cnt = {}
    for k, go, gr, fo, fr, mk in rows:
        cls = ("same" if len(fo) == len(fr) else "fewer" if len(fo) < len(fr) else "more")
        cnt[(mk, cls)] = cnt.get((mk, cls), 0) + 1
        if mk or len(fo) != len(fr):
            print(f"id=0x{k[0]:03X} pos={k[1]} E+{go - O['E'][0]:X}/{gr - R['E'][0]:X} {mk:7s} refs ours {len(fo)} [{fmt(fo)}]  "
                  f"rpcs3 {len(fr)} [{fmt(fr)}]")
    print("summary (mark, ours vs rpcs3 referrer count):", {f"{m or 'other'}:{c}": v for (m, c), v in sorted(cnt.items())})
    # offsets (block, off) that refer to records in RPCS3: same place in ours, what is there?
    pos_same = sum(1 for k, go, gr, fo, fr, mk in rows for x in fr if x in fo)
    print(f"RPCS3 referrer slots that hold the matching record pointer at the SAME block offset in ours: {pos_same} of "
          f"{sum(len(r[4]) for r in rows)}")

    if a.obj:
        g = int(a.obj, 16); n, off = which(R, g)
        print(f"\n-- object around rpcs3 {g:08X} ({n}+{off:X}) vs ours {O[n][0] + off:08X} --")
        lo = max(0, off - 0x80) & ~3
        for o in range(lo, min(lo + 0x200, len(R[n][1])), 16):
            wr = struct.unpack_from(">4I", R[n][1], o); wo = struct.unpack_from(">4I", O[n][1], o)
            cells = []
            for x, y in zip(wr, wo):
                t = xlate(R, O, x)
                eq = "=" if x == y else ("~" if t == y else "!")
                cells.append(f"{x:08X}{eq}{y:08X}")
            print(f"  {n}+{o:06X}  " + "  ".join(cells))


if __name__ == "__main__":
    main()
