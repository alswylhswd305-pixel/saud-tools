"""clause_counts.py -- per-texture (t0) BEGIN/END counts: RPCS3 capture vs each of our dense frames (min..max).
  python clause_counts.py RPCS3_MANIFEST OUR_RSXCAP_DIR FIRST LAST"""
import collections, glob, os, re, sys
KV = re.compile(r"(\w+)=(\S+)")
R = collections.Counter(); Rn = collections.Counter()
for ln in open(sys.argv[1]):
    if re.match(r"be[0-9]+ ", ln):
        d = dict(KV.findall(ln))
        if int(d["ranges"]):
            R[(d["rt"][2:], d["t0"][2:])] += 1; Rn[(d["rt"][2:], d["t0"][2:])] += int(d["n"])
per = []
for i in range(int(sys.argv[3]), int(sys.argv[4]) + 1):
    c = collections.Counter(); last = None
    for ln in open(os.path.join(sys.argv[2], f"frame_{i:02d}_b0", "manifest.txt")):
        if re.match(r"op\d+ DRAW", ln):
            d = dict(KV.findall(ln))
            if d["be"] != last:
                c[(d["rt"][2:], d["t0"][2:])] += 1; last = d["be"]
    per.append(c)
keys = set(R) | set().union(*per)
rows = []
for k in keys:
    v = [c[k] for c in per]
    rows.append((R[k] - max(v), k, R[k], min(v), max(v)))
rows.sort(reverse=True)
print("rt        t0        RPCS3  ours(min..max)   RPCS3 n")
for dlt, k, r, lo, hi in rows:
    if r > hi or (r == 0 and hi > 0 and lo > 0):
        print(f"{k[0]} {k[1]}  {r:5d}  {lo:4d}..{hi:<4d}  {Rn[k]:8d}")
print("sum RPCS3 extra over our max:", sum(r - hi for dlt, k, r, lo, hi in rows if r > hi))
