"""spu_corr.py LOG -- correlate SPU interpreter log lines with the [sf-pace1801] 300-present segments (log has no timestamps;
segments are the only clock). Read-only. Salem 2026-12-05."""
import re, sys, json
import numpy as np
log = sys.argv[1]
segs = []; cur = dict(interp=0, smc=0, other_spu=0, lines=0)
rx = re.compile(r"presents=(\d+) in ([\d.]+)s = ([\d.]+) game fps \| interval ms <12:(\d+) 12-20:(\d+) 20-28:(\d+) 28-36:(\d+) 36-50:(\d+) 50-100:(\d+) 100-250:(\d+) >=250:(\d+) \| over33=(\d+) avg=([\d.]+) max=([\d.]+)")
first_pace = False
for l in open(log, errors="replace"):
    if "[sf-pace1801] presents=" in l:
        m = rx.search(l)
        if m:
            g = m.groups(); cur.update(secs=float(g[1]), fps=float(g[2]), b=[int(x) for x in g[3:11]], avg=float(g[12]), mx=float(g[13])); segs.append(cur); cur = dict(interp=0, smc=0, other_spu=0, lines=0)
        continue
    if "interpreting unlifted" in l: cur["interp"] += 1
    elif "[spu-smc]" in l: cur["smc"] += 1
    elif l.startswith("[spu"): cur["other_spu"] += 1
print("segments", len(segs), "log tail (no closing pace line): interp", cur["interp"], "smc", cur["smc"])
print("seg  secs  fps   >=28ms  >=50ms  max_ms  interp_hits  hits/s  smc")
rows = []
for i, s in enumerate(segs):
    late = s["b"][3] + s["b"][4] + s["b"][5] + s["b"][6] + s["b"][7]; late50 = sum(s["b"][5:8])
    late_ref = sum(s["b"][2:]) if s["fps"] > 45 else sum(s["b"][4:])   # 60 fps run: >=20 ms ; 30 fps run: >=36 ms
    rows.append((i, s["secs"], s["fps"], late, late50, s["mx"], s["interp"], s["interp"] / s["secs"], s["smc"], late_ref))
    print("%3d %5.1f %5.1f %6d %6d %8.1f %8d %7.2f %5d" % rows[-1][:9])
a = np.array([[r[6], r[3], r[5]] for r in rows], float)
if len(a) > 3 and a[:, 0].std() > 0 and a[:, 1].std() > 0: print("corr(interp hits, late>=28ms)=%.2f  corr(interp hits, max interval)=%.2f" % (np.corrcoef(a[:, 0], a[:, 1])[0, 1], np.corrcoef(a[:, 0], a[:, 2])[0, 1]))
json.dump(rows, open(log + ".spucorr.json", "w"))