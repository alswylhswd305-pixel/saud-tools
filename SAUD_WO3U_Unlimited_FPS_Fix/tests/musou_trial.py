# musou_trial.py TAG -- from a freshly started sandbox game: title -> Free Mode -> Battle of Yiling (Ma Chao team, Easy)
# -> walk into the opening enemy group -> Ma Chao's Musou -> 30 backbuffer captures. Same inputs every run (A/B tests).
import subprocess, sys, os, time
from PIL import Image
tag = sys.argv[1]; H = os.path.dirname(os.path.abspath(__file__))
def c(*s): subprocess.run([sys.executable, os.path.join(H, 'cmd.py')] + list(s), check=True)
c('wait:8000', 'START', 'wait:3000', 'A', 'wait:4000', 'DOWN', 'wait:600', 'A', 'wait:3500',   # title, main menu -> Free Mode
  'A', 'wait:2500', 'A', 'wait:2000', 'DOWN', 'wait:600', 'A', 'wait:1500', 'LEFT', 'wait:500', 'A', 'wait:22000',
  'UP', 'wait:500', 'A', 'wait:15000', f'shot:{tag}_ready', 'A', 'wait:9000')
steps = ['stick:340:1800']
steps += [f'shot:{tag}_pre', 'B', 'wait:1800']
for i in range(30): steps += [f'shot:{tag}_{i:02d}', 'wait:90']
c(*steps)
S = os.path.join(H, '..', 'sandbox_game', 'shots'); out = os.path.join(H, 'shots')
ims = [Image.open(os.path.join(S, f'{tag}_{i:02d}.bmp')).resize((480, 270)) for i in range(30)]
g = Image.new('RGB', (480 * 6, 270 * 5))
for i, im in enumerate(ims): g.paste(im, ((i % 6) * 480, (i // 6) * 270))
g.save(os.path.join(out, f'{tag}_grid.png')); print('grid', os.path.join(out, f'{tag}_grid.png'))
