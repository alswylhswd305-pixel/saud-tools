import re,sys
L=open(r'C:\Program Files (x86)\Steam\steamapps\common\WARRIORS OROCHI 3 Ultimate\SAUD_WO3U.log',encoding='utf-8',errors='replace').read().splitlines()
start=L.index(next(l for l in L if 'Unlimited FPS Fix 1.4.4' in l))
L=L[start:]
wins=[(a,b) for a,b in [x.split('-') for x in sys.argv[1:]]]
rs=[];cur={}
for l in L:
    t=l[:8]
    m=re.search(r'stats: native present ([\d.]+) fps .*max ([\d.]+)\).*game CPU (\d+)%',l)
    if m: cur={'t':t,'fps':float(m[1]),'max':float(m[2]),'cpu':int(m[3])}; rs.append(cur); continue
    m=re.search(r'in-between .*?: (\d+) rendered, (\d+) frames without.*bl|in-between \(interpolated\) frames: (\d+) rendered, (\d+) frames without',l)
    if m and cur: cur['gen']=int(m[3] or m[1]); cur['skip']=int(m[4] or m[2])
    m=re.search(r'rejected by safety check (\d+), ambiguous pairs kept (\d+), pixel-shader-only uploads kept (\d+)',l)
    if m and cur: cur['rej']=int(m[1]); cur['amb']=int(m[2]); cur['ps']=int(m[3])
    m=re.search(r'replay ([\d.]+) \+ buffer restore ([\d.]+) \+ safety check ([\d.]+) \+ overlay ([\d.]+) \+ present ([\d.]+) = ([\d.]+) ms \| generated (\d+)/s, at most (\d+)',l)
    if m and cur: cur['work']=tuple(float(x) for x in m.groups()[:6]); cur['gps']=int(m[7]); cur['lim']=int(m[8])
for a,b in wins:
    w=[r for r in rs if a<=r['t']<=b and 'gen' in r]
    if not w: print(a,b,'none'); continue
    f=[r['fps'] for r in w]; c=[r['cpu'] for r in w]; g=[r['gen'] for r in w]; wk=[r['work'] for r in w if 'work' in r]
    avg=lambda x: sum(x)/len(x)
    print(f"{a}-{b}: n={len(w)} native fps avg {avg(f):.2f} min {min(f):.2f} | worst frame {max(r['max'] for r in w):.1f} ms | CPU avg {avg(c):.0f}% max {max(c)}% | generated/5s avg {avg(g):.0f} min {min(g)} | total fps ~{avg(f)+avg(g)/5:.0f} | rejects {sum(r.get('rej',0) for r in w)} amb {sum(r.get('amb',0) for r in w)} ps-only {sum(r.get('ps',0) for r in w)} | skip {sum(r['skip'] for r in w)}")
    if wk: print('   work ms avg: replay %.2f restore %.2f safety %.2f overlay %.2f present %.2f total %.2f (max total %.2f) | limit min %d'%tuple([avg([x[i] for x in wk]) for i in range(6)]+[max(x[5] for x in wk), min(r.get('lim',9) for r in w)]))
for l in L:
    if re.search(r'FAULT|error|fail|below 45|trying|crash',l,re.I) and 'controller' not in l: print('EV',l[:200])
