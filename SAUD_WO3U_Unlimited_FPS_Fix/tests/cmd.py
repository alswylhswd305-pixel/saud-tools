# cmd.py step step ... -- send automation steps to the sandbox game (virtual Xbox pad + backbuffer shots) and wait.
# steps: A B X Y LB RB LT RT LS RS BACK START UP DOWN LEFT RIGHT  (tap)   NAME*ms (hold)   A+RB (together)
#        stick:<angle>:<ms>  rstick:<angle>:<ms>  wait:<ms>  shot:<name>  mark:<text>
import math, os, sys, time
D = os.environ.get("WO3U_DIR", r"C:\Users\souds\Documents\Codex\SAUD_WO3U_Unlimited_FPS_Fix\sandbox_game")
BIT = dict(UP=0x1, DOWN=0x2, LEFT=0x4, RIGHT=0x8, START=0x10, BACK=0x20, LS=0x40, RS=0x80, LB=0x100, RB=0x200,
           A=0x1000, B=0x2000, X=0x4000, Y=0x8000)
def stick(a):
    r = math.radians(float(a)); return int(32767 * math.sin(r)), int(32767 * math.cos(r))
lines = []
for st in sys.argv[1:]:
    if st.startswith('wait:'): lines.append('wait ' + st[5:]); continue
    if st.startswith('shot:'): lines.append('shot ' + st[5:]); continue
    if st.startswith('mark:'): lines.append('mark ' + st[5:]); continue
    if st.startswith('dump:'): lines.append('dump ' + st[5:]); continue
    ms = 100
    if '*' in st: st, ms = st.split('*'); ms = int(ms)
    if st.startswith('stick:') or st.startswith('rstick:'):
        k, a, ms = st.split(':'); x, y = stick(a)
        lines.append(('pad 0 0 0 %d %d 0 0 %s' if k == 'stick' else 'pad 0 0 0 0 0 %d %d %s') % (x, y, ms))
        continue
    m = lt = rt = 0; lx = ly = 0
    for b in st.split('+'):
        if b == 'LT': lt = 255
        elif b == 'RT': rt = 255
        elif b.startswith('L@'): lx, ly = stick(b[2:])
        else: m |= BIT[b]
    lines.append('pad %x %d %d %d %d 0 0 %d' % (m, lt, rt, lx, ly, ms))
done = os.path.join(D, 'saud_cmd.done'); ok = True
for i in range(0, len(lines), 60):            # the game reads at most 64 lines per file
    if os.path.exists(done): os.remove(done)
    tmp = os.path.join(D, 'saud_cmd.tmp'); open(tmp, 'w').write('\n'.join(lines[i:i + 60]) + '\n')
    os.replace(tmp, os.path.join(D, 'saud_cmd.txt'))   # atomic: the game never sees a half-written file
    t = time.time()
    while not os.path.exists(done) and time.time() - t < 600: time.sleep(0.05)
    ok = ok and os.path.exists(done)
print('done' if ok else 'TIMEOUT', len(lines), 'steps')
