# triples_eval.py TAG -- score the P/I/N captures in sandbox_game\shots and save a sheet of the worst ones.
import os, sys
from PIL import Image, ImageChops, ImageStat
H = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(H, '..', 'sandbox_game', 'shots'); tag = sys.argv[1]
def d(a, b): return sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3
rows, bad = [], []
for i in range(1, 40):
    f = [os.path.join(S, 'pair%d_%s.bmp' % (i, t)) for t in 'PIN']
    if not all(map(os.path.exists, f)): continue
    P, I, N = [Image.open(x).resize((480, 270)) for x in f]; a, b, c = d(P, I), d(I, N), d(P, N)
    rows.append('%d:%.1f/%.1f/%.1f' % (i, a, b, c))
    if max(a, b) > c + 2: bad.append(i)
print('P-I/I-N/P-N:', ' '.join(rows)); print('bad in-between frames: %d of %d %s' % (len(bad), len(rows), bad))
if bad:
    g = Image.new('RGB', (2880, 540 * min(3, len(bad))))
    for r, i in enumerate(bad[:3]):
        for c2, t in enumerate('PIN'): g.paste(Image.open(os.path.join(S, 'pair%d_%s.bmp' % (i, t))).resize((960, 540)), (c2 * 960, r * 540))
    g.save(os.path.join(H, 'shots', tag + '_bad.png'))
