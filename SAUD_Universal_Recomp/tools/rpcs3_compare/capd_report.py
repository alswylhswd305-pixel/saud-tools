"""capd_report.py -- summarise an RSX_CAP folder from the capdiag side exe (walls investigation, 2026-12-05).

  python capd_report.py RSXCAP_DIR [--ref NAME=picture ...]

For every frame_* folder: begin_end_clauses (guest BEGIN/END pairs that frame, the unit RPCS3's debug overlay calls
"draw calls"), backend draw records, CLEAR records, DRAW records, total vertices, DRAW records per render target, and
the match score (frame_match.py: 64x36 grey + edge NCC) of backbuffer.bmp against each --ref picture.
Read-only: it only opens the files.
"""
import argparse, glob, os, re, sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame_match import thumb, ncc  # noqa: E402


def parse(mf):
    t = open(mf, encoding="utf-8", errors="replace").read().splitlines()
    rec = {"bec": None, "frame": None, "draws": None, "clear": 0, "draw": 0, "verts": 0, "rt": Counter()}
    for ln in t:
        m = re.match(r"begin_end_clauses=(\d+)", ln)
        if m: rec["bec"] = int(m.group(1)); continue
        m = re.match(r"frame_count=(\d+) draws=(\d+)", ln)
        if m: rec["frame"], rec["draws"] = int(m.group(1)), int(m.group(2)); continue
        if ln.startswith("--- vp constants") or ln.startswith("--- small passes"):
            break
        m = re.match(r"op\d+ CLEAR", ln)
        if m: rec["clear"] += 1; continue
        m = re.match(r"op\d+ DRAW\s+rt=(0x[0-9A-F]+).*? n=(\d+) ", ln)
        if m:
            rec["draw"] += 1; rec["verts"] += int(m.group(2)); rec["rt"][m.group(1)] += 1
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("capdir"); ap.add_argument("--ref", action="append", default=[])
    a = ap.parse_args()
    refs = []
    for r in a.ref:
        n, p = r.split("=", 1); refs.append((n, thumb(p)))
    hdr = f"{'folder':<16}{'frame':>7}{'BEGIN/END':>10}{'records':>8}{'CLEAR':>6}{'DRAW':>6}{'verts':>9}  " + \
          "".join(f"{n:>10}" for n, _ in refs) + "  draws per render target"
    print(hdr)
    for d in sorted(glob.glob(os.path.join(a.capdir, "frame_*"))):
        mf = os.path.join(d, "manifest.txt")
        if not os.path.isfile(mf):
            continue
        r = parse(mf)
        sc = ""
        bb = os.path.join(d, "backbuffer.bmp")
        if refs and os.path.isfile(bb):
            fa, fe = thumb(bb)
            sc = "".join(f"{0.6 * ncc(ra, fa) + 0.4 * ncc(re_, fe):>10.3f}" for _, (ra, re_) in refs)
        rts = " ".join(f"{k}:{v}" for k, v in r["rt"].most_common(4))
        print(f"{os.path.basename(d):<16}{r['frame'] or 0:>7}{r['bec'] if r['bec'] is not None else -1:>10}{r['draws'] or 0:>8}"
              f"{r['clear']:>6}{r['draw']:>6}{r['verts']:>9}  {sc}  {rts}")


if __name__ == "__main__":
    main()
