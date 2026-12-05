"""sw3z_radar_adapter.py -- SW3Z (BLJM60313) cull snapshot -> SAUD Engine Diagnostics 1.0 capture JSON (2026-12-05).

First REAL adapter for Saud's Geometry Scanner (tools/diagnostics/radar.py). Geometry only.

Source: one raw snapshot from cullcam_sampler.py --raw (read-only process-memory reads; works on RPCS3 and on our
build): camera block 0x130 | the 8 StageObjVFCull job inputs (8 x 100 entries of 0x60) | the 8 job outputs.
  - inventory: all 800 cull entries = every static stage object the game culls (boxes at entry +0x30 min / +0x3C max,
    world units, Y up -> top-down X/Z). Identical on both engines for the same stage.
  - "rendered": True if the job reported the entry IN VIEW (type-5 output record whose pointer = entry +0x28), else
    False. This is the game's own visibility decision (what it will stream and draw), NOT a confirmed pixel on screen.
  - "collision": null (not captured yet).
  - id: "sw3z_" + sha1 of the rounded box (stable across builds: no pointers or draw indices); "src" = job/entry.
  - geometry_complete: false (this inventory covers the cull system's static objects only, not terrain/characters).
Snapshots compared against each other must be taken at the same camera (vfcull_raw.py --ref shows the difference).

  python sw3z_radar_adapter.py RAW.bin --source reference|current --scene "TEXT" --out CAPTURE.json [--label TEXT]
"""
import argparse, glob, hashlib, json, os, struct, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
# repo layout: tools/diagnostics/adapters/<this file>; vfcull_raw.py lives in tools/rpcs3_compare/
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "rpcs3_compare"))
from vfcull_raw import parse, FRN, INN, OUTN

RADAR_DIR = os.path.dirname(HERE)                      # tools/diagnostics (radar.py)


def capture(raw_path, source, scene, label="", exclude_larger=0.0):
    raw = open(raw_path, "rb").read()
    if len(raw) < FRN + INN + OUTN:
        raise SystemExit(f"{raw_path}: short snapshot ({len(raw)} bytes)")
    P, ents, outs = parse(raw)
    l2 = {}
    for j in range(8):
        for k in range(100):
            l2[struct.unpack_from(">I", raw, FRN + j * 0x2580 + k * 0x60 + 0x28)[0]] = (j, k)
    shown, unmatched = set(), 0
    for j in range(8):
        for t, v, _ in outs[j]:
            if t == 5:
                if v in l2:
                    shown.add(l2[v])
                else:
                    unmatched += 1
    geo, ids, excluded = [], set(), []
    for j in range(8):
        for k, mn, mx in ents[j]:
            key = ",".join(f"{v:.1f}" for v in (*mn, *mx))
            oid = "sw3z_" + hashlib.sha1(key.encode()).hexdigest()[:12]
            n = 2
            while oid in ids:                       # identical boxes: keep IDs unique and deterministic
                oid = f"{oid.split('#')[0]}#{n}"; n += 1
            ids.add(oid)
            if exclude_larger and max(mx[0] - mn[0], mx[2] - mn[2]) > exclude_larger:
                # declared, never silent: e.g. the stage-wide sky/terrain bound that shrinks the top-down map to dots
                excluded.append({"id": oid, "src": f"job {j} entry {k}", "w": float(mx[0] - mn[0]),
                                 "d": float(mx[2] - mn[2]), "rendered": (j, k) in shown})
                continue
            geo.append({"id": oid, "x": float(mn[0]), "z": float(mn[2]),
                        "w": max(float(mx[0] - mn[0]), 0.01), "d": max(float(mx[2] - mn[2]), 0.01),
                        "rendered": (j, k) in shown, "collision": None,
                        "src": f"job {j} entry {k}", "y_min": float(mn[1]), "y_max": float(mx[1])})
    apex = np.linalg.lstsq(P[:4, :3], -P[:4, 3], rcond=None)[0]
    return {
        "scene": scene, "source": source,
        "coordinate_space": "SW3Z world X/Z (Y up), StageObjVFCull entry AABB min/extent",
        "time_origin": "single StageObjVFCull snapshot (no time axis)",
        "level_basis": "n/a (geometry only, no audio)", "priority_basis": "n/a (geometry only, no audio)",
        "demo": False, "geometry_complete": False, "audio_complete": False, "duration": 1.0,
        "geometry": geo, "audio": [],
        "producer": {"tool": "sw3z_radar_adapter.py", "label": label, "raw": os.path.basename(raw_path),
                     "raw_md5": hashlib.md5(raw).hexdigest(), "objects": len(geo), "in_view": len(shown),
                     "type5_records_not_matching_an_entry": unmatched,
                     "camera_apex": [round(float(v), 1) for v in apex],
                     "excluded_larger_than": exclude_larger or None, "excluded": excluded,
                     "rendered_means": "reported in view by the game's StageObjVFCull SPU job (visibility decision, "
                                       "not a confirmed pixel)", "collision": "not captured (null)"}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("raw"); ap.add_argument("--source", required=True, choices=["reference", "current"])
    ap.add_argument("--scene", required=True); ap.add_argument("--out", required=True); ap.add_argument("--label", default="")
    ap.add_argument("--exclude-larger-than", type=float, default=0.0,
                    help="leave out objects whose X or Z extent exceeds this (world units); listed in producer.excluded")
    a = ap.parse_args()
    raw = a.raw if os.path.isfile(a.raw) else sorted(glob.glob(os.path.join(a.raw, "s_*.bin")))[0]
    cap = capture(raw, a.source, a.scene, a.label, a.exclude_larger_than)
    sys.path.insert(0, RADAR_DIR)
    from radar import validate                        # the analyzer's own schema check
    validate(cap)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(cap, f, indent=1, allow_nan=False)
    p = cap["producer"]
    print(f"{a.out}: {p['objects']} objects, {p['in_view']} in view, apex {p['camera_apex']}, "
          f"unmatched type-5 {p['type5_records_not_matching_an_entry']}")


if __name__ == "__main__":
    main()
