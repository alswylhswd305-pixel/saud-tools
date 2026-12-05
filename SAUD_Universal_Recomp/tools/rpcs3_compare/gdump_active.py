"""gdump_active.py -- SW3Z object streaming state, ours vs RPCS3, from two guest dumps (memscan.py --guest-dump).

Chain found 2026-12-05 (block E = the game's 0x5E00000 main heap, same offsets on both sides):
  placement record (0xE0, +0xB4 = own address)
  <- entry   (0x60 array near E+0x2336000):  +0x04 -> record, +0x08 -> L2
     L2      (0x60 array near E+0x2309000):  +0x30 = active flag (1 = streamed in), +0x4C -> L3
     L3      (0x20 array near E+0x2320000):  +0x0C -> live instance (0 = none)

  python gdump_active.py OURS_DIR RPCS3_DIR [--missing "x,z;..."] [--present "x,z;..."] [--list]
"""
import argparse, collections, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gdump_compare import load
from placement_table import records


def state(blocks, ent_off):
    lo, E = blocks["E"]
    l2 = struct.unpack_from(">I", E, ent_off + 8)[0] - lo
    if not 0 <= l2 < len(E) - 0x60:
        return None
    act = struct.unpack_from(">I", E, l2 + 0x30)[0]
    l3 = struct.unpack_from(">I", E, l2 + 0x4C)[0] - lo
    inst = struct.unpack_from(">I", E, l3 + 0x0C)[0] if 0 <= l3 < len(E) - 0x20 else None
    return act, inst, l2


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ours"); ap.add_argument("rpcs3")
    ap.add_argument("--missing", default=""); ap.add_argument("--present", default=""); ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    pp = lambda s: {tuple(int(float(v)) for v in m.split(",")) for m in s.split(";") if m}
    miss, pres = pp(a.missing), pp(a.present)
    O, R = load(a.ours), load(a.rpcs3)
    lo, E = O["E"]
    rec = records(E); gaddr = {lo + o: o for o in rec}
    words = struct.unpack_from(">%dI" % (0x40000 // 4), E, 0x2320000)
    c = collections.Counter(); rows = []
    for i, v in enumerate(words):
        if v not in gaddr:
            continue
        s = 0x2320000 + i * 4 - 4; r = rec[gaddr[v]]; xz = (r["pos"][0], r["pos"][2])
        t = "MISS" if xz in miss else "PRES" if xz in pres else "other"
        so, sr = state(O, s), state(R, s)
        if so is None or sr is None:
            continue
        k = (t, so[0], bool(so[1]), sr[0], bool(sr[1]))
        c[k] += 1; rows.append((t, r["id"], xz, so, sr))
    print("(mark, ours active, ours has instance, rpcs3 active, rpcs3 has instance): count")
    for k, n in sorted(c.items()):
        print(f"  {k}: {n}")
    for t, i, xz, so, sr in rows:
        if a.list or t != "other" or (so[0], bool(so[1])) != (sr[0], bool(sr[1])):
            print(f"{t:5s} id=0x{i:03X} {str(xz):16s} L2 E+{so[2]:X}  ours act={so[0]} inst={so[1] or 0:08X}  "
                  f"rpcs3 act={sr[0]} inst={sr[1] or 0:08X}")


if __name__ == "__main__":
    main()
