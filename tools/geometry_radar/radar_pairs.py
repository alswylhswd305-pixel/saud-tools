"""radar_pairs.py -- match StageObjVFCull snapshots of two runs by camera and count in-view differences (2026-12-05).

For every reference snapshot (RPCS3) the current-run snapshot (our build) with the nearest camera is found: camera
apex distance (world units) and the angle between the view directions. For pairs within --max-dist / --max-deg it
counts, over all stage objects (box-hash ids from sw3z_radar_adapter.capture):
  red   = in view on the reference, not in view on ours   (what the radar paints red)
  extra = in view on ours, not on the reference
  fewer_parts = in view on both, but fewer of its parts reported in view on ours
Snapshots flagged "torn" by the sampler (frustum changed while it read the job buffers) are skipped. The camera of a
snapshot is the frustum block the jobs read; outputs can lag it by a frame while the camera moves, so a "still" flag
marks snapshots whose camera did not change for >= --still seconds (more trustworthy than mid-flight ones).

  python radar_pairs.py REF_DIR CUR_DIR [--max-dist 60] [--max-deg 1.5] [--out pairs.json] [--exclude-larger-than 50000]
"""
import argparse, glob, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sw3z_radar_adapter import capture, parse_any


def load_run(d, excl):
    meta = {}
    jl = os.path.join(d, "cullcam.jsonl")
    lines = [json.loads(x) for x in open(jl, encoding="utf-8")] if os.path.isfile(jl) else []
    for i, r in enumerate(lines):
        nxt = lines[i + 1]["t"] if i + 1 < len(lines) else r["t"] + 999
        if "raw" in r:
            meta[r["raw"]] = {"t": r["t"], "torn": bool(r.get("torn")), "hold": round(nxt - r["t"], 2)}
    snaps = []
    for fn in sorted(glob.glob(os.path.join(d, "raw", "s_*.bin"))):
        m = meta.get(os.path.basename(fn), {"t": None, "torn": False, "hold": 0})
        if m["torn"]:
            continue
        raw = open(fn, "rb").read()
        P = parse_any(raw)[0]
        apex = np.linalg.lstsq(P[:4, :3], -P[:4, 3], rcond=None)[0]
        v = P[4, :3] / (np.linalg.norm(P[4, :3]) or 1)
        cap = capture(fn, "current", "pairs", exclude_larger=excl)
        inview = {g["id"] for g in cap["geometry"] if g["rendered"]}
        src = {g["id"]: g["src"] for g in cap["geometry"]}
        parts = {g["id"]: g.get("parts_in_view", 0) for g in cap["geometry"] if g["rendered"]}
        snaps.append({"file": fn, "t": m["t"], "hold": m["hold"], "apex": apex, "v": v, "in": inview, "src": src,
                      "parts": parts,
                      "n": len(cap["geometry"]), "jobs": cap["producer"]["jobs"]})
    return snaps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ref"); ap.add_argument("cur")
    ap.add_argument("--max-dist", type=float, default=60.0); ap.add_argument("--max-deg", type=float, default=1.5)
    ap.add_argument("--still", type=float, default=1.0); ap.add_argument("--out", default="")
    ap.add_argument("--exclude-larger-than", type=float, default=50000.0)
    a = ap.parse_args()
    R = load_run(a.ref, a.exclude_larger_than); C = load_run(a.cur, a.exclude_larger_than)
    print(f"ref {len(R)} snapshots, cur {len(C)} snapshots")
    if not R or not C:
        return
    CA = np.array([c["apex"] for c in C]); CV = np.array([c["v"] for c in C])
    pairs = []
    for r in R:
        dist = np.linalg.norm(CA - r["apex"], axis=1)
        ang = np.degrees(np.arccos(np.clip(CV @ r["v"], -1, 1)))
        score = dist + 40.0 * ang
        i = int(np.argmin(score)); c = C[i]
        if dist[i] > a.max_dist or ang[i] > a.max_deg:
            continue
        red = sorted(r["in"] - c["in"]); extra = sorted(c["in"] - r["in"])
        fewer = sorted(x for x in r["in"] & c["in"] if c["parts"].get(x, 0) < r["parts"].get(x, 0))
        pairs.append({"ref": os.path.basename(r["file"]), "cur": os.path.basename(c["file"]), "t_ref": r["t"],
                      "t_cur": c["t"], "dist": round(float(dist[i]), 1), "deg": round(float(ang[i]), 2),
                      "still": r["hold"] >= a.still and c["hold"] >= a.still, "ref_in": len(r["in"]),
                      "cur_in": len(c["in"]), "red": len(red), "extra": len(extra), "fewer_parts": len(fewer),
                      "red_src": [r["src"].get(x) for x in red], "extra_src": [c["src"].get(x) for x in extra],
                      "apex": [round(float(x), 1) for x in r["apex"]]})
    still = [p for p in pairs if p["still"]]
    summ = {"ref": a.ref, "cur": a.cur, "pairs": len(pairs), "still_pairs": len(still),
            "jobs_ref": R[0]["jobs"], "jobs_cur": C[0]["jobs"], "objects": R[0]["n"]}
    for name, sel in (("all", pairs), ("still", still)):
        if sel:
            reds = [p["red"] for p in sel]
            summ[name] = {"red_median": float(np.median(reds)), "red_max": int(max(reds)),
                          "pairs_with_red": sum(1 for x in reds if x), "extra_max": int(max(p["extra"] for p in sel)),
                          "fewer_parts_max": int(max(p["fewer_parts"] for p in sel))}
    print(json.dumps(summ, indent=1))
    if a.out:
        json.dump({"summary": summ, "pairs": pairs}, open(a.out, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
