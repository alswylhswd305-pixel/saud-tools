"""memscan_show.py -- print the hits of memscan.py scan.json as 32-bit big-endian words (and floats).
  python memscan_show.py scan.json [--n 12] [--keys 14500.0,58500.0;...]"""
import json, struct, sys, argparse
ap = argparse.ArgumentParser(); ap.add_argument("scan"); ap.add_argument("--n", type=int, default=12); ap.add_argument("--keys", default="")
ap.add_argument("--dz", type=int, default=0)
a = ap.parse_args()
r = json.load(open(a.scan)); keys = [k for k in a.keys.split(";") if k]
for grp in ("missing", "present"):
    for k, v in r[grp].items():
        if keys and k not in keys:
            continue
        v = [h for h in v if not a.dz or h["dz"] == a.dz]
        print(f"{grp} {k}: {len(v)} hits")
        for h in v[:a.n]:
            c = bytes.fromhex(h["ctx"])
            w = [struct.unpack(">I", c[i:i + 4])[0] for i in range(0, len(c) - 3, 4)]
            f = [struct.unpack(">f", c[i:i + 4])[0] for i in range(0, len(c) - 3, 4)]
            s = " ".join(f"{x:08X}" for x in w)
            print(f"   {h['host']} dz={h['dz']:2d}  {s}")
            print("        " + " ".join(f"{x:9.1f}" if abs(x) < 1e6 and (abs(x) > 1e-3 or x == 0) else "        ." for x in f))
