"""compare_fix.py -- before / after / RPCS3 panel of the SW3Z castle-town shot (walls fix check, 2026-12-05).

Picks the run frame that best matches the RPCS3 town reference (NCC on thumbnails), prints the top scores against both
references, and writes OUT_PNG: [before = ref_town_ours.bmp | after = best run frame | RPCS3 reference].
  python compare_fix.py RUN_FRAMES_DIR OUT_PNG
"""
import glob, os, sys, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame_match import ncc
from rpcs3_rsxcap import thumb_im
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
BEFORE = os.path.join(HERE, "ref_town_ours.bmp")
RP = os.path.join(HERE, "rpcs3dbg_20261205-021824", "frames", "f_0347547.jpg")
frames, out = sys.argv[1], sys.argv[2]
rr = thumb_im(Image.open(RP))[0]; rb = thumb_im(Image.open(BEFORE))[0]
sc = []
for f in sorted(glob.glob(os.path.join(frames, "f_*.jpg"))):
    t = thumb_im(Image.open(f))[0]
    sc.append((ncc(t, rr), ncc(t, rb), f))
best = sorted(sc, reverse=True)[:5]
for a, b, f in best:
    print(f"vs RPCS3 {a:.4f}  vs before {b:.4f}  {os.path.basename(f)}")
W = 640
ims = [Image.open(p).convert("RGB") for p in (BEFORE, best[0][2], RP)]
ims = [im.resize((W, int(im.size[1] * W / im.size[0]))) for im in ims]
H = max(im.size[1] for im in ims)
c = Image.new("RGB", (W * 3 + 20, H + 24), "white"); d = ImageDraw.Draw(c)
for i, (im, lab) in enumerate(zip(ims, ("BEFORE (ours, old layout)", "AFTER ([saud-jobbss] fix)", "RPCS3 reference"))):
    c.paste(im, (i * (W + 10), 24)); d.text((i * (W + 10) + 4, 4), lab, fill="black")
c.save(out); print("wrote", out, "after frame", os.path.basename(best[0][2]))
