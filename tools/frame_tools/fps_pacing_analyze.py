"""fps_pacing_analyze.py RUNDIR -- per-window stats from fps_pacing_run.py output (read-only). Salem 2026-12-05."""
import csv, glob, json, os, re, sys, time, statistics as st, datetime
import numpy as np
run = sys.argv[1]; REFRESH = 1000.0/144.05
def pct(a, p): return float(np.percentile(a, p)) if len(a) else None
def stats(iv):
    iv = np.asarray(iv, float)
    if not len(iv): return {}
    return dict(n=int(len(iv)), mean=round(float(iv.mean()),2), p50=round(pct(iv,50),2), p95=round(pct(iv,95),2), p99=round(pct(iv,99),2), max=round(float(iv.max()),2),
                gt16_7=int((iv>16.7).sum()), gt25=int((iv>25).sum()), gt33_4=int((iv>33.4).sum()))
# frametime (ours)
ft = None; mid = None
fp = os.path.join(run, "frametime.csv")
if os.path.exists(fp) and os.path.getsize(fp) > 100:
    L = open(fp, errors="replace").read().splitlines(); m = re.search(r"wall=(\d+):(\d+):([\d.]+)", L[0])
    rows = [r for r in csv.DictReader(L[1:] if L[0].startswith("#") else L) if r.get("n")]
    ft = [(float(r["wall_ms"]) / 1000.0, float(r["dt_ms"]), int(r["draws"]), int(r["batches"]), float(r["present_ms"])) for r in rows]
tx = {}
tp = os.path.join(run, "threads_ext.csv")
if os.path.exists(tp):
    for r in csv.DictReader(open(tp, errors="replace")):
        tx.setdefault(int(r["tid"]), []).append((float(r["epoch"]), float(r["cpu_ms"]), r["name"], r["start"]))
out = []
for jf in sorted(glob.glob(os.path.join(run, "dd_*.csv.json"))):
    j = json.load(open(jf)); cf = jf[:-5]
    rows = [l.split(",") for l in open(cf).read().splitlines() if l]
    if not rows: continue
    pt = np.array([float(r[0]) for r in rows]); isd = np.array([int(r[2]) for r in rows])
    dpt = pt[isd == 1]; iv = np.diff(dpt) * 1000.0; allv = np.diff(pt) * 1000.0
    secs = 30.0; d = json.loads(j["dd"]) if j["dd"].startswith("{") else {}
    res = dict(window=j["n"], t_start_s=j["t_start_s"], updates_per_s=round(len(pt)/secs,2), distinct_per_s=round(len(dpt)/secs,2),
               screen_distinct_interval_ms=stats(iv))
    # refresh-multiple pattern of distinct intervals
    if len(iv):
        k = np.rint(iv / REFRESH).astype(int); res["pattern_refreshes"] = {str(a): int((k == a).sum()) for a in sorted(set(k.tolist())) if (k == a).sum() >= max(3, 0.01*len(k))}
        # longest run of repeated (non-distinct) updates
    b = j.get("epoch_begin"); 
    if ft and b:
        d0 = datetime.datetime.fromtimestamp(b).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        sel = [r for r in ft if b <= d0 + r[0] < b + secs]
        dts = [r[1] for r in sel]
        res["present_interval_ms"] = stats(dts); res["presents_per_s"] = round(len(sel)/secs, 2)
        res["presents_with_0_draws"] = int(sum(1 for r in sel if r[2] == 0)); res["present_call_ms_mean"] = round(float(np.mean([r[4] for r in sel])), 3) if sel else None
        res["draws_per_present_mean"] = round(float(np.mean([r[2] for r in sel])), 1) if sel else None
    if tx and b:
        th = []
        for tid, s in tx.items():
            a = [x for x in s if x[0] >= b and x[0] <= b + secs]
            if len(a) > 5:
                cpu = (a[-1][1] - a[0][1]) / ((a[-1][0] - a[0][0]) * 10.0)   # % of one core
                th.append((round(cpu, 1), tid, a[0][2], a[0][3]))
        th.sort(reverse=True); res["threads_top"] = th[:8]
    out.append(res)
json.dump(out, open(os.path.join(run, "analysis.json"), "w"), indent=1)
for r in out: print(json.dumps(r)[:900])