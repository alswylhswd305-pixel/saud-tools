"""radar_preview.py -- PNG preview of a SAUD Diagnostics report (top-down X/Z, radar colours), full map + zoom on the
objects that are not gray, with the camera apex from the capture's producer block. Chat/report use only.
  python radar_preview.py REPORT.json CAPTURE_REF.json OUT.png [TITLE]"""
import json, sys
from PIL import Image, ImageDraw
COL = {"verified": "#22c55e", "collision_only": "#eab308", "missing": "#ef4444", "missing_render": "#ef4444",
       "no_collision": "#3b82f6", "render_match": "#8cb4a5", "unknown": "#8593a4", "extra": "#b28af4",
       "position_mismatch": "#f59e0b"}
rep = json.load(open(sys.argv[1])); cap = json.load(open(sys.argv[2])); out = sys.argv[3]
title = sys.argv[4] if len(sys.argv) > 4 else rep["scene"]
geo = rep["geometry"]; pr = cap["producer"]
# one camera (single snapshot) or the camera path of a union capture (radar_union.py: camera_apexes)
cams = [pr["camera_apex"]] if pr.get("camera_apex") else pr.get("camera_apexes", [])
def panel(objs, box, W, H, label):
    x0, z0, x1, z1 = box; s = min((W - 20) / (x1 - x0), (H - 40) / (z1 - z0))
    im = Image.new("RGB", (W, H), "#111e2a"); d = ImageDraw.Draw(im)
    for st in ("unknown", "render_match", "verified", "missing_render", "missing", "collision_only", "no_collision"):
        for o in objs:
            if o["status"] != st: continue
            a = (10 + (o["x"] - x0) * s, 30 + (o["z"] - z0) * s); b = (a[0] + max(2, o["w"] * s), a[1] + max(2, o["d"] * s))
            d.rectangle([a, b], outline=COL[st], width=2 if st != "unknown" else 1)
    for i, cam in enumerate(cams):
        cx, cz = 10 + (cam[0] - x0) * s, 30 + (cam[2] - z0) * s
        r = 6 if len(cams) == 1 else 3
        d.ellipse([cx - r, cz - r, cx + r, cz + r], outline="white", width=2 if r == 6 else 1)
        if i == 0:
            d.text((cx + 8, cz - 6), "camera" if len(cams) == 1 else f"cameras ({len(cams)})", fill="white")
    d.text((8, 6), label, fill="#d6e1ea")
    return im
xs = [o["x"] for o in geo] + [o["x"] + o["w"] for o in geo]; zs = [o["z"] for o in geo] + [o["z"] + o["d"] for o in geo]
full = panel(geo, (min(xs), min(zs), max(xs), max(zs)), 560, 600, f"whole stage ({len(geo)} cull objects), X right / Z down")
hot = [o for o in geo if o["status"] != "unknown"]
hx = [o["x"] for o in hot] + [o["x"] + o["w"] for o in hot] + [c[0] for c in cams]; hz = [o["z"] for o in hot] + [o["z"] + o["d"] for o in hot] + [c[2] for c in cams]
m = 0.06 * max(max(hx) - min(hx), max(hz) - min(hz))
zoom = panel(geo, (min(hx) - m, min(hz) - m, max(hx) + m, max(hz) + m), 760, 600, "zoom: objects the game reported in view")
c = rep["geometry_counts"]
canvas = Image.new("RGB", (1330, 660), "#0b1420"); dd = ImageDraw.Draw(canvas)
dd.text((10, 8), f"{title}  |  red (missing render) {c.get('missing_render', 0)}  green (render match) {c.get('render_match', 0)}  gray (out of view / no claim) {c.get('unknown', 0)}", fill="#e7edf5")
canvas.paste(full, (5, 40)); canvas.paste(zoom, (568, 40)); canvas.save(out); print("wrote", out)
