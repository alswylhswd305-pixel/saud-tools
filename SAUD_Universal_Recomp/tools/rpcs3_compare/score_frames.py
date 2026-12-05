"""score_frames.py -- NCC of every recorder frame in a run against a reference picture; prints the top matches."""
import glob, os, sys, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame_match import ncc
from rpcs3_rsxcap import thumb_im
from PIL import Image
ref = thumb_im(Image.open(sys.argv[2]))[0]
fr = sorted(glob.glob(os.path.join(sys.argv[1], "f_*.jpg")))
sc = [(ncc(thumb_im(Image.open(f))[0], ref), f) for f in fr]
for s, f in sorted(sc, reverse=True)[:5]:
    print(round(s, 4), os.path.basename(f))
print(len(fr), "frames")
