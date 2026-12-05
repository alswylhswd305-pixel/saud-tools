import sys, glob, os, time
from PIL import Image
run = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "run_*")))
run = max(run, key=lambda r: os.path.getmtime(os.path.join(r, "presses.jsonl")) if os.path.exists(os.path.join(r, "presses.jsonl")) else 0)
tok = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-" else ""
wait = float(sys.argv[2]) if len(sys.argv) > 2 else 0
if tok: open(os.path.join(run, "inject.txt"), "w").write(tok)
time.sleep(wait)
fs = sorted(glob.glob(os.path.join(run, "frames", "f_*.jpg")))
sel = [fs[-1], fs[max(0, len(fs) - 6)]]
W = Image.new("RGB", (640 * 2, 360))
for k, f in enumerate(sel): W.paste(Image.open(f).resize((640, 360)), (k * 640, 0))
W.save(os.path.join(os.path.dirname(os.path.abspath(__file__)), "prev", "peek.jpg"))
print(os.path.basename(run), os.path.basename(fs[-1]), "pick lines:", sum(1 for l in open(os.path.join(run, "presses.jsonl")) if "pick" in l))