# pace_trial.py TAG -- fresh sandbox game: title -> Free Mode -> Battle of Yiling -> 35 s of running/fighting with no
# screenshots (they stall frames), then prints the DLL's stats lines logged during that window to tests\results\TAG.txt
import subprocess, sys, os, time
tag = sys.argv[1]; H = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(os.environ.get('WO3U_DIR', os.path.join(H, '..', 'sandbox_game')), 'SAUD_WO3U.log')
def c(*s): subprocess.run([sys.executable, os.path.join(H, 'cmd.py')] + list(s), check=True)
c('wait:8000', 'START', 'wait:3000', 'A', 'wait:4000', 'DOWN', 'wait:600', 'A', 'wait:3500',
  'A', 'wait:2500', 'A', 'wait:2000', 'DOWN', 'wait:600', 'A', 'wait:1500', 'LEFT', 'wait:500', 'A', 'wait:22000',
  'UP', 'wait:500', 'A', 'wait:15000', 'A', 'wait:6000', 'mark:PACE_START')
dd = subprocess.Popen([os.path.join(H, '..', 'tools', 'saud_dd_count.exe'), '25'], stdout=subprocess.PIPE, text=True)
steps = []
for i in range(8): steps += ['stick:%d:2200' % (i * 45), 'X*60', 'wait:150', 'X*60', 'wait:150', 'X*60', 'wait:150', 'Y*60', 'wait:600']
steps += ['mark:PACE_END']
c(*steps)
lines = open(LOG, encoding='utf-8', errors='replace').read().splitlines()
s = next(i for i, l in enumerate(lines) if 'MARK' in l and 'PACE_START' in l)
e = next(i for i, l in enumerate(lines) if 'MARK' in l and 'PACE_END' in l)
out = [l for l in lines[s:e + 1] if any(k in l for k in ('stats:', 'pacing', 'latency', 'MARK', 'fullscreen', 'SetFull'))]
out.append('screen (desktop duplication, distinct images): ' + dd.communicate()[0].strip())
os.makedirs(os.path.join(H, 'results'), exist_ok=True)
open(os.path.join(H, 'results', tag + '.txt'), 'w').write('\n'.join(out) + '\n')
print('\n'.join(out))
