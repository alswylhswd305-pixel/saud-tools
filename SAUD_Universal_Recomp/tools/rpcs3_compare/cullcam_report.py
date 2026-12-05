"""cullcam_report.py -- condense a cullcam.jsonl timeline (cullcam_sampler.py) into segments.

A segment = consecutive samples whose camera apex stays within --tol world units of the segment start and whose yaw
stays within 2 degrees.  Prints start/end time, sample count, apex, yaw, and the max type-5 counts of jobs 1 and 2
(the jobs that cover the castle-town objects).
  python cullcam_report.py DIR/cullcam.jsonl [--tol 300] [--from T] [--to T]
"""
import argparse, json, math

ap = argparse.ArgumentParser(); ap.add_argument("f"); ap.add_argument("--tol", type=float, default=300)
ap.add_argument("--from", dest="t0", type=float, default=0); ap.add_argument("--to", dest="t1", type=float, default=1e9)
a = ap.parse_args()
rows = [json.loads(l) for l in open(a.f) if l.strip()]
rows = [r for r in rows if a.t0 <= r["t"] <= a.t1]
segs = []
for r in rows:
    if segs:
        s = segs[-1]
        d = math.dist(s["cam0"], r["cam"]); dy = abs((r["yaw"] - s["yaw0"] + 180) % 360 - 180)
        if d <= a.tol and dy <= 2:
            s["t1"] = r["t"]; s["n"] += 1; s["cam1"] = r["cam"]; s["yaw1"] = r["yaw"]
            s["j1"] = max(s["j1"], r["type5_per_job"][1]); s["j2"] = max(s["j2"], r["type5_per_job"][2]); continue
    segs.append({"t0": r["t"], "t1": r["t"], "n": 1, "cam0": r["cam"], "cam1": r["cam"], "yaw0": r["yaw"], "yaw1": r["yaw"],
                 "j1": r["type5_per_job"][1], "j2": r["type5_per_job"][2]})
print(f"{len(rows)} samples, {len(segs)} segments (tol {a.tol})")
for s in segs:
    print(f"  t {s['t0']:7.2f}-{s['t1']:7.2f}  n={s['n']:4d}  cam {s['cam0']} -> {s['cam1']}  yaw {s['yaw0']:6.1f} -> "
          f"{s['yaw1']:6.1f}  max type5 job1/job2 {s['j1']}/{s['j2']}")
