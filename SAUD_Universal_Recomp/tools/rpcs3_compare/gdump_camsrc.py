"""gdump_camsrc.py -- where does each side keep the camera the cull jobs saw?  (walls, 2026-12-05)

For each guest dump: solves the cull camera apex from the frustum block E+0x2B7EC00, then lists every aligned
big-endian float triple within --tol of that apex in all dumped blocks (= copies of that camera's eye), and prints
what the OTHER dump holds at the same block offset.  Copies that exist on one side only show which camera
variable differs.
  python gdump_camsrc.py OURS_DIR RPCS3_DIR [--tol 400]
"""
import argparse, os, struct, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gdump_compare import load


def apex(B):
    lo, E = B["E"]
    P = np.array(struct.unpack_from(">20f", E, 0x2B7EC00)).reshape(5, 4)
    return np.linalg.lstsq(P[:4, :3], -P[:4, 3], rcond=None)[0], P[4, :3]


def triples(B, c, tol):
    out = []
    for n, (lo, b) in B.items():
        f = np.frombuffer(b[: len(b) // 4 * 4], dtype=">f4").astype(np.float64)
        with np.errstate(invalid="ignore"):
            m = (np.abs(f[:-2] - c[0]) < tol) & (np.abs(f[1:-1] - c[1]) < tol) & (np.abs(f[2:] - c[2]) < tol)
        for i in np.nonzero(m)[0]:
            out.append((n, int(i) * 4))
    return out


def fl(B, n, off, k=8):
    lo, b = B[n]
    if off < 0 or off + 4 * k > len(b):
        return None
    return [round(v, 1) for v in struct.unpack_from(">%df" % k, b, off)]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ours"); ap.add_argument("rpcs3"); ap.add_argument("--tol", type=float, default=400)
    a = ap.parse_args()
    D = {"ours": load(a.ours), "rpcs3": load(a.rpcs3)}
    for side, other in (("ours", "rpcs3"), ("rpcs3", "ours")):
        c, v = apex(D[side])
        print(f"== {side}: cull apex {np.round(c).astype(int).tolist()}  view dir {np.round(v, 3).tolist()}")
        for n, off in triples(D[side], c, a.tol):
            lo = D[side][n][0]
            print(f"  {n}+{off:07X} (guest {lo + off:08X})  {side}: {fl(D[side], n, off - 16)}")
            print(f"  {'':34s}{other}: {fl(D[other], n, off - 16)}")


if __name__ == "__main__":
    main()
