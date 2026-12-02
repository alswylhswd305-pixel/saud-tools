# endurance.py MINUTES TAG -- fresh sandbox game -> battle -> MINUTES of continuous running/fighting/Musou, then a
# summary of every stats window (fps, frame-time max, CPU, pacing) to tests\results\TAG.txt. Detects a crash/hang.
import subprocess, sys, os, time, re
mins = float(sys.argv[1]); tag = sys.argv[2]; H = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(H, '..', 'sandbox_game', 'SAUD_WO3U.log')
def c(*s): subprocess.run([sys.executable, os.path.join(H, 'cmd.py')] + list(s), check=True, timeout=900)
c('wait:8000', 'START', 'wait:3000', 'A', 'wait:4000', 'DOWN', 'wait:600', 'A', 'wait:3500',
  'A', 'wait:2500', 'A', 'wait:2000', 'DOWN', 'wait:600', 'A', 'wait:1500', 'LEFT', 'wait:500', 'A', 'wait:22000',
  'UP', 'wait:500', 'A', 'wait:15000', 'A', 'wait:6000', 'mark:END_START')
t0 = time.time(); k = 0
while time.time() - t0 < mins * 60:
    steps = []
    for i in range(4):
        steps += ['stick:%d:1800' % ((k * 4 + i) * 37 % 360), 'X*60', 'wait:150', 'X*60', 'wait:150', 'X*60', 'wait:150', 'Y*60', 'wait:500']
    steps += ['B', 'wait:3000', 'RB*60', 'wait:1500']   # Musou when the gauge allows, then a switch/skill
    c(*steps); k += 1
c('mark:END_END')
lines = open(LOG, encoding='utf-8', errors='replace').read().splitlines()
s = next(i for i, l in enumerate(lines) if 'END_START' in l)
st = [l for l in lines[s:] if 'stats:' in l]
fps = [float(re.search(r'native present ([\d.]+)', l).group(1)) for l in st]
mx = [float(re.search(r'max ([\d.]+)\)', l).group(1)) for l in st]
cpu = [float(re.search(r'game CPU (\d+)%', l).group(1)) for l in st]
pace = [l for l in lines[s:] if 'on-screen pacing' in l]
summary = ['%s: %.1f min, %d stats windows' % (tag, mins, len(st)),
           'fps per 5 s window: min %.2f  median %.2f  max %.2f' % (min(fps), sorted(fps)[len(fps) // 2], max(fps)),
           'windows below 59.5 fps: %d (loading/area transitions count here)' % sum(f < 59.5 for f in fps),
           'worst single frame %.1f ms; windows with a frame > 50 ms: %d' % (max(mx), sum(m > 50 for m in mx)),
           'game CPU %% of one core: median %.0f' % sorted(cpu)[len(cpu) // 2],
           'pacing windows even: %d / %d' % (sum('-> even' in l for l in pace), len(pace)),
           'game still running: %s' % bool(subprocess.run(['tasklist', '/FI', 'IMAGENAME eq WO3U.exe'], capture_output=True, text=True).stdout.count('WO3U.exe'))]
os.makedirs(os.path.join(H, 'results'), exist_ok=True)
open(os.path.join(H, 'results', tag + '.txt'), 'w').write('\n'.join(summary + [''] + st + pace) + '\n')
print('\n'.join(summary))
