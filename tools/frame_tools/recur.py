import sys, collections
import numpy as np
f = sys.argv[1]
rows = [l.split(",") for l in open(f).read().splitlines() if l]
pt = [float(r[0]) for r in rows]; h = [r[3] for r in rows]; isd = [int(r[2]) for r in rows]
last = {}; gaps = []
for t, hh, d in zip(pt, h, isd):
    if d and hh in last and t - last[hh] > 0.05: gaps.append(round(t - last[hh], 3))
    last[hh] = t
c = collections.Counter(h); rep = sum(1 for v in c.values() if v > 1)
print("rows", len(rows), "unique hashes", len(c), "hashes seen >1x", rep)
print("recurrence gap s (top):", collections.Counter([round(g, 2) for g in gaps]).most_common(6))