"""radar_union.py -- one radar capture pair for a whole camera sequence (e.g. a battle intro), from radar_pairs.py output.

A single snapshot only colours what one camera saw. Here every matched pair (reference snapshot, current snapshot at
the nearest camera) of a radar_pairs.py JSON is used:
  reference rendered = in view in at least one reference snapshot of the pairs
  current   rendered = in view in at least one of the current snapshots matched to them
  parts_in_view      = the most parts reported in view in any of those snapshots
So red = seen on RPCS3 at some point of the sequence but never in view on ours at the matched cameras. One-frame edge
flicker (an object entering view one frame earlier on one side) does not become red this way.
Both captures pass the analyzer's own validate(); producer lists every snapshot used.

  python radar_union.py PAIRS.json --scene TEXT --ref-out R.json --cur-out C.json [--max-dist 30] [--label TEXT]
"""
import argparse, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sw3z_radar_adapter import capture, RADAR_DIR


def union(files, source, scene, label, excl):
    base = None; seen = {}; parts = {}; cams = []
    for fn in files:
        cap = capture(fn, source, scene, label, excl)
        cams.append(cap["producer"]["camera_apex"])
        if base is None:
            base = cap
        for g in cap["geometry"]:
            if g["rendered"]:
                seen[g["id"]] = True
                parts[g["id"]] = max(parts.get(g["id"], 0), g.get("parts_in_view", 0))
    for g in base["geometry"]:
        g["rendered"] = bool(seen.get(g["id"]))
        g["parts_in_view"] = parts.get(g["id"], 0)
    p = base["producer"]
    p.update({"tool": "radar_union.py (+ sw3z_radar_adapter.py)", "raw": None, "raw_md5": None,
              "snapshots": [os.path.basename(f) for f in files], "snapshot_dir": os.path.dirname(os.path.abspath(files[0])),
              "in_view": sum(1 for g in base["geometry"] if g["rendered"]), "camera_apex": None, "camera_apexes": cams,
              "rendered_means": "reported in view by the game's StageObjVFCull SPU job in at least one snapshot of the "
                                "sequence (visibility decision, not a confirmed pixel)"})
    base["time_origin"] = "union of matched StageObjVFCull snapshots (no time axis)"   # must match on both captures
    return base


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pairs"); ap.add_argument("--scene", required=True)
    ap.add_argument("--ref-out", required=True); ap.add_argument("--cur-out", required=True)
    ap.add_argument("--max-dist", type=float, default=30.0); ap.add_argument("--label", default="")
    ap.add_argument("--exclude-larger-than", type=float, default=50000.0)
    a = ap.parse_args()
    d = json.load(open(a.pairs, encoding="utf-8"))
    use = [p for p in d["pairs"] if p["dist"] <= a.max_dist]
    rf = [os.path.join(d["summary"]["ref"], "raw", p["ref"]) for p in use]
    cf = sorted(set(os.path.join(d["summary"]["cur"], "raw", p["cur"]) for p in use))
    sys.path.insert(0, RADAR_DIR)
    from radar import validate
    for files, src, out in ((rf, "reference", a.ref_out), (cf, "current", a.cur_out)):
        cap = union(files, src, a.scene, a.label, a.exclude_larger_than)
        cap["producer"]["pairs_file"] = os.path.abspath(a.pairs); cap["producer"]["pairs_used"] = len(use)
        cap["producer"]["pair_max_dist"] = a.max_dist
        validate(cap)
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        json.dump(cap, open(out, "w", encoding="utf-8"), indent=1, allow_nan=False)
        print(f"{out}: {len(files)} snapshots, {cap['producer']['objects']} objects, {cap['producer']['in_view']} in view")


if __name__ == "__main__":
    main()
