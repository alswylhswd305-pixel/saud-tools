"""vfcull_raw.py -- compare StageObjVFCull job outputs with the clean-room model, per raw snapshot.

Model (decoded from the job's lifted SPU code, validated on the RPCS3 town dump): an entry is reported (type 5,
value = view-plane distance of its nearest box corner) when
  - its box is inside the 4 side planes (n.p+d <= 0 for the corner with the smallest n.p),
  - the farthest corner's view-plane distance is > camera block +0x50 (near, 64.0),
  - the nearest corner's distance is < D, D = float at camera block +0x64 + 8*class if > 0.0011920929, else +0x54 (far),
    class = signed byte at placement record +0x3C (record pointer = entry +0x24; job skips records whose +0x40 byte is 1/2).
Raw snapshot (cullcam_sampler.py --raw): camera block 0x130 | inputs 8*0x2580 | outputs 8*0x4B80 (records from +0x10).
Class bytes come from a guest dump (--classes DUMP_DIR; placement records are identical on both sides).
  python vfcull_raw.py RAW_DIR --classes DUMP_DIR [--yaw 43.6] [--jobs 0-7] [--detail] [--limit N] [--ref RAWFILE]
"""
import argparse, glob, os, struct, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vfcull_ref import test_box
from gdump_compare import load

FRN, INN, OUTN = 0x130, 0x2580 * 8, 0x4B80 * 8


def classes(dump):
    lo, E = load(dump)["E"]; out = {}
    for j in range(8):
        for k in range(100):
            o = 0x2336780 + j * 0x2580 + k * 0x60
            rp = struct.unpack_from(">I", E, o + 0x24)[0] - lo
            out[(j, k)] = (struct.unpack_from(">b", E, rp + 0x3C)[0], E[rp + 0x40]) if 0 <= rp < len(E) - 0x50 else (None, None)
    return out


def parse(raw):
    P = np.array(struct.unpack_from(">20f", raw, 0), dtype=np.float64).reshape(5, 4)
    ents = [[(k, np.array(struct.unpack_from(">3f", raw, FRN + j * 0x2580 + k * 0x60 + 0x30)),
              np.array(struct.unpack_from(">3f", raw, FRN + j * 0x2580 + k * 0x60 + 0x3C))) for k in range(100)] for j in range(8)]
    outs = []
    for j in range(8):
        p = FRN + INN + j * 0x4B80 + 0x10; end = FRN + INN + (j + 1) * 0x4B80 - 0x14; recs = []
        while p < end:
            t, sz = struct.unpack_from(">2I", raw, p)
            if t not in (2, 5) or sz not in (0x10, 0x14):
                break
            recs.append((t, struct.unpack_from(">I", raw, p + 8)[0], struct.unpack_from(">f", raw, p + 12)[0])); p += sz
        outs.append(recs)
    return P, ents, outs


def model(raw, P, ents, cls, j):
    near_lim, far_def = struct.unpack_from(">2f", raw, 0x50)
    res = []
    for k, mn, mx in ents[j]:
        c, st = cls.get((j, k), (None, None))
        if c is None or st in (1, 2):
            continue
        ins, near, worst = test_box(P, mn, mx)
        farc = float(P[4, :3] @ np.where(P[4, :3] >= 0, mx, mn) + P[4, 3])
        o = 0x64 + 8 * c
        d = struct.unpack_from(">f", raw, o)[0] if 0 <= o <= 0x12C else None
        D = d if (d is not None and d > 0.0011920929) else far_def
        res.append((k, ins, near, farc, c, D, ins and farc > near_lim and D > near))
    return res


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("raw"); ap.add_argument("--classes", required=True)
    ap.add_argument("--yaw", type=float, default=43.6); ap.add_argument("--jobs", default="0-7")
    ap.add_argument("--detail", action="store_true"); ap.add_argument("--limit", type=int, default=999); ap.add_argument("--ref", default="")
    a = ap.parse_args()
    cls = classes(a.classes)
    j0, j1 = (int(x) for x in a.jobs.split("-")) if "-" in a.jobs else (int(a.jobs), int(a.jobs))
    ref = open(a.ref, "rb").read()[:FRN] if a.ref else None
    shown = 0
    for fn in sorted(glob.glob(os.path.join(a.raw, "s_*.bin"))):
        raw = open(fn, "rb").read()
        if len(raw) < FRN + INN + OUTN:
            continue
        P, ents, outs = parse(raw)
        yaw = float(np.degrees(np.arctan2(P[4, 0], P[4, 2])))
        if abs(yaw - a.yaw) > 3:
            continue
        c = np.linalg.lstsq(P[:4, :3], -P[:4, 3], rcond=None)[0]
        print(f"{os.path.basename(fn)}  apex {np.round(c).astype(int).tolist()} yaw {yaw:.1f}")
        if ref is not None:
            dt = [(o, struct.unpack_from(">f", ref, o)[0], struct.unpack_from(">f", raw, o)[0]) for o in range(0x50, FRN, 4)
                  if ref[o:o + 4] != raw[o:o + 4]]
            print(f"  camera-block table (+0x50..+0x12F) words differing from --ref: {len(dt)} {[(hex(o), r, s) for o, r, s in dt[:12]]}")
        tot = [0, 0, 0]
        for j in range(j0, j1 + 1):
            ours = sorted(r[2] for r in outs[j] if r[0] == 5)
            m = model(raw, P, ents, cls, j); want = sorted((x for x in m if x[6]), key=lambda x: x[2])
            left = list(ours); missing = []
            for x in want:
                v = min(left, key=lambda y: abs(y - x[2])) if left else None
                if v is not None and abs(v - x[2]) <= max(1.0, abs(x[2]) * 1e-4):
                    left.remove(v)
                else:
                    missing.append(x)
            tot[0] += len(ours); tot[1] += len(want); tot[2] += len(missing)
            print(f"  job {j}: ours type5 {len(ours)}, model {len(want)}, model entries NOT output by ours {len(missing)}, "
                  f"ours values not in model {len(left)}")
            if a.detail:
                for k, ins, near, farc, cc, D, ok in missing:
                    mn, mx = ents[j][k][1], ents[j][k][2]
                    print(f"     entry {k:2d} class {cc:3d} D {D:8.1f} near {near:8.1f} far {farc:8.1f}  box "
                          f"{np.round(mn).astype(int).tolist()} - {np.round(mx).astype(int).tolist()}")
                if left:
                    print(f"     ours values not in model: {[round(v, 1) for v in left][:12]}")
        print(f"  all jobs: ours {tot[0]}, model {tot[1]}, model entries not output {tot[2]}")
        shown += 1
        if shown >= a.limit:
            break


if __name__ == "__main__":
    main()
