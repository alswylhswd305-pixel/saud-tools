"""vfcull_ref.py -- clean-room reference model of the SW3Z StageObjVFCull SPU job, checked against a guest dump.

Job j (0..7) reads 100 entries (0x60 each) at E+0x2336780 + j*0x2580 and the shared frustum block E+0x2B7EC00
(5 planes n.p+d >= 0 inside, then near/far and distance tables) and writes type-5 records [5, 0x10, L2, near-plane
distance of the box's nearest corner] into E+0x2B49200 + j*0x4B80 (+0x10..).  Entry: +0x30 box min xyz, +0x3C box
max xyz.  The L2 that a record points to is matched to its entry through the entry index order (see --show).

This script recomputes the plane test for every entry and compares with the dump's own job output.
  python vfcull_ref.py DUMP_DIR [--jobs 0-7] [--show]
"""
import argparse, os, struct, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gdump_compare import load

ENT, FR, OUT = 0x2336780, 0x2B7EC00, 0x2B49200


def planes(E, fr=FR):
    return np.array(struct.unpack_from(">20f", E, fr), dtype=np.float64).reshape(5, 4)


def entry_boxes(E, j):
    out = []
    for k in range(100):
        o = ENT + j * 0x2580 + k * 0x60
        mn = np.array(struct.unpack_from(">3f", E, o + 0x30)); mx = np.array(struct.unpack_from(">3f", E, o + 0x3C))
        out.append((o, mn, mx))
    return out


def job_output(E, lo, j, out=OUT):
    p = out + j * 0x4B80 + 0x10; recs = []
    while True:
        t, sz = struct.unpack_from(">2I", E, p)
        if t not in (2, 5) or sz not in (0x10, 0x14):
            break
        ptr = struct.unpack_from(">I", E, p + 8)[0]; v = struct.unpack_from(">f", E, p + 12)[0]
        recs.append((t, ptr - lo, v)); p += sz
    return recs


def test_box(P, mn, mx):
    """(inside all 5 planes, near-plane distance of the nearest corner, worst plane value)"""
    # measured on the RPCS3 dump: side planes 0..3 are n.p+d <= 0 inside; plane 4 passes through the eye with the view
    # direction as normal (positive in front) and gives the record's distance value.
    worst = -1e30
    for n in P[:4]:
        nvx = np.where(n[:3] >= 0, mn, mx)                   # corner with the smallest n.p
        worst = max(worst, float(n[:3] @ nvx + n[3]))
    front = float(P[4, :3] @ np.where(P[4, :3] >= 0, mx, mn) + P[4, 3])
    near = float(P[4, :3] @ np.where(P[4, :3] >= 0, mn, mx) + P[4, 3])
    return worst <= 0 and front >= 0, near, worst


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dump"); ap.add_argument("--jobs", default="0-7"); ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    B = load(a.dump); lo, E = B["E"]; P = planes(E)
    j0, j1 = (int(x) for x in a.jobs.split("-")) if "-" in a.jobs else (int(a.jobs), int(a.jobs))
    for j in range(j0, j1 + 1):
        recs = job_output(E, lo, j); t5 = {r[2]: r for r in recs if r[0] == 5}
        vals = sorted(round(r[2], 1) for r in recs if r[0] == 5)
        model = []
        for o, mn, mx in entry_boxes(E, j):
            ins, dn, worst = test_box(P, mn, mx)
            if ins:
                model.append(round(dn, 1))
        model.sort()
        # match by near-plane distance value (records carry it; L2 order is not the entry order)
        mv = list(model); hit = 0
        for v in vals:
            m = min(mv, key=lambda x: abs(x - v)) if mv else None
            if m is not None and abs(m - v) <= max(1.0, abs(v) * 1e-4):
                hit += 1; mv.remove(m)
        print(f"job {j}: dump type5 {len(vals)}, model inside {len(model)}, value matches {hit}")
        if a.show:
            print(f"   dump  {vals}")
            print(f"   model {model}")


if __name__ == "__main__":
    main()
