"""map2_compare.py -- walls fix, second-map check (2026-12-05).

For every RPCS3 frame in a time window (the battle-intro flyover), find the best-matching frame in each PC run
(thumbnail NCC on grey levels and on the edge map; the edge map reacts more to missing buildings/props) and report
mean / median / min of those best scores per PC run. Writes a panel: rows = sample RPCS3 frames, columns = RPCS3 then
each PC run's best match.

  python map2_compare.py --rp RPCS3_FRAMES --rp-win 300:330 --pc fix=PC_FRAMES --pc off=PC_FRAMES2 \
         [--pc-win fix=310:340 --pc-win off=300:335] --out panel.png [--rows 6]
Windows are seconds from each run's start (frame names are f_<ms>.jpg). Without --pc-win the whole run is searched.
"""
import argparse, glob, os, statistics, sys, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rpcs3_rsxcap import thumb_im
from PIL import Image, ImageDraw
import numpy as np

MASK = None          # boolean (36, 64): True = pixel used. --mask-tl blanks RPCS3's debug-overlay corner.


def ncc(a, b):
    m = MASK if MASK is not None else np.ones(a.shape, bool)
    x = a[m].astype(np.float64); y = b[m].astype(np.float64)
    x -= x.mean(); y -= y.mean()
    d = np.sqrt((x * x).sum() * (y * y).sum())
    return float((x * y).sum() / d) if d > 0 else 0.0


def frames(d, win=None):
    out = []
    for f in sorted(glob.glob(os.path.join(d, "f_*.jpg"))):
        t = int(os.path.basename(f)[2:9]) / 1000.0
        if win is None or win[0] <= t <= win[1]:
            out.append((t, f))
    return out


def win_of(s):
    a, b = s.split(":"); return float(a), float(b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rp", required=True); ap.add_argument("--rp-win", required=True)
    ap.add_argument("--pc", action="append", required=True); ap.add_argument("--pc-win", action="append", default=[])
    ap.add_argument("--out", required=True); ap.add_argument("--rows", type=int, default=6)
    ap.add_argument("--step", type=int, default=2, help="use every Nth RPCS3 frame")
    ap.add_argument("--mask-tl", help="FX,FY: ignore the top-left FX x FY fraction (RPCS3 debug overlay), e.g. 0.62,0.4")
    ap.add_argument("--min-std", type=float, default=0.0, help="skip RPCS3 frames whose grey thumbnail std is below this (fades)")
    a = ap.parse_args()
    global MASK
    if a.mask_tl:
        fx, fy = (float(v) for v in a.mask_tl.split(","))
        MASK = np.ones((36, 64), bool); MASK[:round(36 * fy), :round(64 * fx)] = False
    pwin = dict((kv.split("=", 1)[0], win_of(kv.split("=", 1)[1])) for kv in a.pc_win)
    rp = frames(a.rp, win_of(a.rp_win))[::a.step]
    rp_th = [(t, f, thumb_im(Image.open(f))) for t, f in rp]
    n0 = len(rp_th)
    rp_th = [r for r in rp_th if float(r[2][0].std()) >= a.min_std]
    print(f"RPCS3 {len(rp_th)} frames in {a.rp_win} ({n0 - len(rp_th)} dark/fade frames skipped)")
    runs = []
    for kv in a.pc:
        name, d = kv.split("=", 1)
        fr = frames(d, pwin.get(name))
        th = [(t, f, thumb_im(Image.open(f))) for t, f in fr]
        best = []
        for t, f, (g, e) in rp_th:
            sc = max(((float(ncc(g, pg)), float(ncc(e, pe)), pt, pf) for pt, pf, (pg, pe) in th), key=lambda x: x[0])
            best.append(sc)
        gs = [b[0] for b in best]; es = [b[1] for b in best]
        print(f"{name:6s} {len(th):5d} frames | grey NCC mean {statistics.mean(gs):.4f} median {statistics.median(gs):.4f} "
              f"min {min(gs):.4f} | edge NCC mean {statistics.mean(es):.4f} median {statistics.median(es):.4f} min {min(es):.4f}")
        runs.append((name, best))
    # paired view: per RPCS3 frame, which run matched better
    if len(runs) >= 2:
        n0, b0 = runs[0]; n1, b1 = runs[1]
        wins = sum(1 for x, y in zip(b0, b1) if x[1] > y[1])
        print(f"edge NCC: {n0} better than {n1} on {wins}/{len(b0)} RPCS3 frames")
    W, H = 400, 225
    idx = [round(i * (len(rp_th) - 1) / max(1, a.rows - 1)) for i in range(a.rows)] if rp_th else []
    cols = 1 + len(runs)
    c = Image.new("RGB", (cols * (W + 6), len(idx) * (H + 16) + 18), "white"); d = ImageDraw.Draw(c)
    d.text((4, 2), "RPCS3", fill="black")
    for j, (name, _) in enumerate(runs):
        d.text(((j + 1) * (W + 6) + 4, 2), f"ours: {name}", fill="black")
    for r, i in enumerate(idx):
        y = 18 + r * (H + 16)
        t, f, _ = rp_th[i]
        c.paste(Image.open(f).convert("RGB").resize((W, H)), (0, y + 14)); d.text((4, y), f"{t:.1f}s", fill="black")
        for j, (name, best) in enumerate(runs):
            g, e, pt, pf = best[i]
            c.paste(Image.open(pf).convert("RGB").resize((W, H)), ((j + 1) * (W + 6), y + 14))
            d.text(((j + 1) * (W + 6) + 4, y), f"{pt:.1f}s grey {g:.3f} edge {e:.3f}", fill="black")
    c.save(a.out); print("wrote", a.out)


if __name__ == "__main__":
    main()
