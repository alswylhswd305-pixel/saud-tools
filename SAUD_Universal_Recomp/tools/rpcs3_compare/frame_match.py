"""frame_match.py -- find the frames in a capture folder that best match a reference picture, and measure colour.

  python frame_match.py match REF.png FRAMES_DIR [--top 8] [--from S] [--to S]
      prints the best matching frames (normalised correlation of 64x36 grey thumbnails + edge thumbnails).
  python frame_match.py colour A.png B.png [--grid 4x3]
      mean luminance (Rec.709, 0-255), mean HSV saturation (0-1) and RMS contrast for the whole frame and
      for each grid cell, A and B side by side, plus the B/A ratio.  Read-only: it only opens the pictures.
"""
import argparse, glob, json, os
import numpy as np
from PIL import Image, ImageFilter


def thumb(path, size=(64, 36)):
    im = Image.open(path).convert("L").resize(size, Image.BILINEAR)
    a = np.asarray(im, dtype=np.float32)
    e = np.asarray(im.filter(ImageFilter.FIND_EDGES), dtype=np.float32)
    return a, e


def ncc(a, b):
    a = a - a.mean(); b = b - b.mean()
    d = np.sqrt((a * a).sum() * (b * b).sum())
    return float((a * b).sum() / d) if d > 0 else 0.0


def cmd_match(a):
    ra, re_ = thumb(a.ref)
    out = []
    for f in sorted(glob.glob(os.path.join(a.frames, "f_*.jpg"))):
        t = int(os.path.basename(f)[2:9]) / 1000.0
        if t < a.frm or t > a.to:
            continue
        fa, fe = thumb(f)
        out.append((0.6 * ncc(ra, fa) + 0.4 * ncc(re_, fe), t, f))
    out.sort(reverse=True)
    for s, t, f in out[:a.top]:
        print(f"{s:.3f}  t={t:7.1f}s  {f}")


def stats(rgb):
    x = rgb.astype(np.float32) / 255.0
    lum = 0.2126 * x[..., 0] + 0.7152 * x[..., 1] + 0.0722 * x[..., 2]
    mx = x.max(axis=2); mn = x.min(axis=2)
    sat = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0.0)
    return {"lum": round(float(lum.mean()) * 255, 1), "sat": round(float(sat.mean()), 3), "contrast": round(float(lum.std()) * 255, 1)}


def cmd_colour(a):
    gx, gy = (int(v) for v in a.grid.split("x"))
    A = np.asarray(Image.open(a.a).convert("RGB").resize((1280, 720), Image.LANCZOS))
    B = np.asarray(Image.open(a.b).convert("RGB").resize((1280, 720), Image.LANCZOS))
    rep = {"a": a.a, "b": a.b, "whole": {"a": stats(A), "b": stats(B)}, "cells": []}
    for j in range(gy):
        for i in range(gx):
            ys, ye = j * 720 // gy, (j + 1) * 720 // gy; xs, xe = i * 1280 // gx, (i + 1) * 1280 // gx
            rep["cells"].append({"cell": f"{i},{j}", "a": stats(A[ys:ye, xs:xe]), "b": stats(B[ys:ye, xs:xe])})
    def line(n, c):
        r = lambda k: (c["b"][k] / c["a"][k]) if c["a"][k] else float("nan")
        return (f"{n:>6}  lum {c['a']['lum']:6.1f} -> {c['b']['lum']:6.1f} (x{r('lum'):.2f})   sat {c['a']['sat']:.3f} -> {c['b']['sat']:.3f} (x{r('sat'):.2f})"
                f"   contrast {c['a']['contrast']:5.1f} -> {c['b']['contrast']:5.1f} (x{r('contrast'):.2f})")
    print("A =", a.a); print("B =", a.b)
    print(line("whole", rep["whole"]))
    for c in rep["cells"]:
        print(line(c["cell"], c))
    if a.json:
        json.dump(rep, open(a.json, "w"), indent=1)


def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    m = sp.add_parser("match"); m.add_argument("ref"); m.add_argument("frames"); m.add_argument("--top", type=int, default=8)
    m.add_argument("--from", dest="frm", type=float, default=0.0); m.add_argument("--to", type=float, default=1e9)
    c = sp.add_parser("colour"); c.add_argument("a"); c.add_argument("b"); c.add_argument("--grid", default="4x3"); c.add_argument("--json")
    a = ap.parse_args()
    cmd_match(a) if a.cmd == "match" else cmd_colour(a)


if __name__ == "__main__":
    main()
