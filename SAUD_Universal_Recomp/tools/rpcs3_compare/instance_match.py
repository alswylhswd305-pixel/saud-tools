"""instance_match.py -- match object instances (world matrix c[256..258]) between an RPCS3 RSX capture and our
RSX_CAP vpc.txt (patch_capdiag3), per texture t0, and list the instances RPCS3 draws that we never draw.

  python instance_match.py CAPTURE.rrc.gz OUR_RSXCAP_DIR [--t0 HEX,HEX] [--frames 0,1,2]

Instance key = (t0, rounded translation x, y, z, rotation part).  An RPCS3 instance counts as "ours too" if any of the
given our-frames has it (the camera moves between frames, the object placement does not).
"""
import argparse, collections, gzip, os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rrc_decode import find_commands, decode, reg_block


def rpcs3_instances(path):
    raw = open(path, "rb").read(); d = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
    s, e, n = find_commands(d); w = decode(d, s, e); reg = dict(reg_block(d, e) or {})
    const = {}; load = 0; out = []
    for m, v in w:
        if m == 0x1EFC:
            load = v
        elif 0x1F00 <= m < 0x1F80:
            i = (m - 0x1F00) // 4
            const[(load + i // 4, i % 4)] = struct.unpack("<f", struct.pack("<I", v))[0]
        elif m == 0x1808 and v:
            mat = tuple(const.get((sl, c), 0.0) for sl in (256, 257, 258) for c in range(4))
            out.append({"t0": reg.get(0x1A00, 0), "rt": reg.get(0x0210, 0), "ix": reg.get(0x181C, 0), "m": mat})
        reg[m] = v
    return out


def our_instances(path):
    out = []; last = None
    for ln in open(path):
        d = dict(re.findall(r"(\w+)=(\S+)", ln))
        if d.get("be") == last:
            continue
        last = d.get("be")
        mat = tuple(float(x) for k in ("c256", "c257", "c258") for x in d[k].split(","))
        out.append({"t0": int(d["t0"], 16), "rt": int(d["rt"], 16), "m": mat})
    return out


def key(i):
    m = i["m"]
    return (i["t0"], round(m[3]), round(m[7]), round(m[11]), tuple(round(m[q]) for q in (0, 1, 2, 4, 5, 6, 8, 9, 10)))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("capture"); ap.add_argument("ours")
    ap.add_argument("--t0", default=""); ap.add_argument("--frames", default="")
    a = ap.parse_args()
    want = {int(x, 16) for x in a.t0.split(",") if x}
    R = [i for i in rpcs3_instances(a.capture) if not want or i["t0"] in want]
    frames = sorted(f for f in os.listdir(a.ours) if f.startswith("frame_"))
    if a.frames:
        frames = [frames[int(x)] for x in a.frames.split(",")]
    O = {}
    for f in frames:
        for i in our_instances(os.path.join(a.ours, f, "vpc.txt")):
            if not want or i["t0"] in want:
                O.setdefault(key(i), set()).add(f)
    cr = collections.Counter(key(i) for i in R)
    by_t0 = collections.defaultdict(lambda: [0, 0])
    missing = []
    for k, n in sorted(cr.items()):
        by_t0[k[0]][0] += n
        if k in O:
            by_t0[k[0]][1] += n
        else:
            missing.append((k, n))
    print(f"RPCS3 instances {len(R)} ({len(cr)} distinct), our frames {len(frames)}: {', '.join(frames)}")
    for t0, (n, f) in sorted(by_t0.items()):
        print(f"  t0={t0:08X}: RPCS3 {n}, found in ours {f}, missing {n - f}")
    print("\n-- RPCS3 instances not drawn in any of our frames (t0, x, y, z, rotation) --")
    for k, n in missing:
        print(f"  t0={k[0]:08X} pos=({k[1]}, {k[2]}, {k[3]}) rot={k[4]} x{n}")
    ours_only = [k for k in O if k not in cr]
    print(f"\n-- in ours but not in this RPCS3 frame: {len(ours_only)} --")
    for k in sorted(ours_only)[:40]:
        print(f"  t0={k[0]:08X} pos=({k[1]}, {k[2]}, {k[3]}) rot={k[4]} in {sorted(O[k])[:3]}")


if __name__ == "__main__":
    main()
