"""gdump_walk.py -- from a set of RPCS3-side guest addresses, follow pointers (BFS) through both dumps and report the
first objects whose words differ (after translating RPCS3 pointers into ours).  Objects are taken as SIZE bytes from
each pointer target.
  python gdump_walk.py OURS RPCS3 --start HEX,HEX [--size 0x80] [--depth 3]
"""
import argparse, struct, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gdump_compare import load, which, xlate


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ours"); ap.add_argument("rpcs3")
    ap.add_argument("--start", required=True); ap.add_argument("--size", type=lambda s: int(s, 0), default=0x80)
    ap.add_argument("--depth", type=int, default=3)
    a = ap.parse_args()
    O, R = load(a.ours), load(a.rpcs3)
    seen = set(); front = [(int(x, 16), "start") for x in a.start.split(",")]
    for dep in range(a.depth + 1):
        nxt = []
        for g, path in front:
            if g in seen:
                continue
            seen.add(g); n, off = which(R, g)
            if n is None:
                continue
            rb, ob = R[n][1], O[n][1]; diffs = []
            for i in range(0, min(a.size, len(rb) - off) // 4 * 4, 4):
                x = struct.unpack_from(">I", rb, off + i)[0]; y = struct.unpack_from(">I", ob, off + i)[0]
                if x != y and xlate(R, O, x) != y:
                    diffs.append((i, x, y))
                if dep < a.depth and which(R, x)[0] is not None and x != g:
                    nxt.append((x, f"{path}>{n}+{off:X}[{i:#x}]"))
            if diffs:
                print(f"depth {dep} {n}+{off:X} (rpcs3 {g:08X}) via {path}: {len(diffs)} words differ: "
                      + " ".join(f"[{i:#x}] {x:08X}/{y:08X}" for i, x, y in diffs[:8]))
        front = nxt
    print(f"objects visited: {len(seen)}")


if __name__ == "__main__":
    main()
