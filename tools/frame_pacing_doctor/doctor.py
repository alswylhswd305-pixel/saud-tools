"""SAUD Frame Pacing Doctor — offline, read-only trace analysis."""
import argparse, csv, json, math, statistics as st, html, webbrowser
from pathlib import Path

def number(v):
    try:
        x=float(v); return x if math.isfinite(x) and x>=0 else None
    except (ValueError,TypeError): return None

def percentile(a,p):
    a=sorted(a); k=(len(a)-1)*p; i=int(k); return a[i]+(a[min(i+1,len(a)-1)]-a[i])*(k-i)

def metrics(a,target):
    a=[x for x in a if x is not None and x>0]
    if not a: return None
    b=1000/target; n=len(a); worst=sorted(a,reverse=True)[:max(1,math.ceil(n*.01))]
    return dict(n=n,seconds=round(sum(a)/1000,3),fps=round(1000/st.mean(a),2),p50=round(percentile(a,.5),3),p95=round(percentile(a,.95),3),p99=round(percentile(a,.99),3),max=round(max(a),3),low1=round(1000/st.mean(worst),2),late_pct=round(100*sum(x>b*1.5 for x in a)/n,2),spikes50=sum(x>50 for x in a),jitter=round(st.mean(abs(x-y) for x,y in zip(a,a[1:])) if n>1 else 0,3),budget=round(b,3))

def read_csv(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        rd=csv.DictReader(f); return [{k.strip().lower():v for k,v in r.items() if k} for r in rd]

def positive(r,k):
    v=number(r.get(k)); return v if v and v>0 else None

def analyze(case,base):
    target=float(case.get('target_fps',60)); assert 0<target<=1000,'Invalid target'
    rows=read_csv(base/case['presentmon']); process=case.get('process','').lower(); pid=str(case.get('pid','')); chain=str(case.get('swapchain','')).lower()
    rows=[r for r in rows if (not process or r.get('application','').lower()==process) and (not pid or r.get('processid')==pid) and (not chain or r.get('swapchainaddress','').lower()==chain)]
    groups={(r.get('application',''),r.get('processid',''),r.get('swapchainaddress','')) for r in rows}
    if len(groups)!=1: raise ValueError(f"{case['name']}: select one process/PID/swapchain; found {groups}")
    if not rows: raise ValueError('No rows')
    # Crop after filtering, using elapsed trace time, never trim by performance.
    timekey=next((k for k in ('timeinms','timeinseconds') if all(number(r.get(k)) is not None for r in rows)),None)
    if timekey:
        scale=1 if timekey=='timeinms' else 1000; t0=number(rows[0][timekey]); start=float(case.get('start_s',0)); end=float(case.get('end_s',1e15)); rows=[r for r in rows if start*1000<=(number(r[timekey])-t0)*scale<end*1000]
    elif 'start_s' in case or 'end_s' in case: raise ValueError('Crop needs TimeInMs or TimeInSeconds')
    if not rows: raise ValueError('Empty capture window')
    def series(k,display=False):
        return [positive(r,k) for r in rows if not display or r.get('dropped','').strip() not in ('1','true','True')]
    presented=series('msbetweenpresents'); displayed=series('msbetweendisplaychange',True)
    # Some versions offer DisplayedTime instead; duration of shown frame, not CPU frame time.
    display_source='MsBetweenDisplayChange'
    if not any(displayed): displayed=series('displayedtime',True); display_source='DisplayedTime'
    p=metrics(presented,target); d=metrics(displayed,target)
    if not p and not d: raise ValueError('No supported positive present/display timing fields')
    types={}
    for r in rows:
        t=r.get('frametype','').strip() or 'Unavailable'; types[t]=types.get(t,0)+1
    drop_known=[r for r in rows if r.get('dropped','').strip().lower() in ('0','1','true','false')]
    drop=sum(r['dropped'].lower() in ('1','true') for r in drop_known) if drop_known else None
    engine=None
    if case.get('engine'):
        er=read_csv(base/case['engine']); ids=[r.get('simulation_id','') for r in er]; ids=[x for x in ids if x!='']
        unique=sum(x!=y for x,y in zip(ids,ids[1:]))+1 if ids else None
        def stats(k):
            a=[number(r.get(k)) for r in er]; a=[v for v in a if v is not None]; return dict(p95=round(percentile(a,.95),3),mean=round(st.mean(a),3)) if a else None
        engine=dict(n=len(er),simulation_id_coverage=len(ids),adjacent_repeats=len(ids)-unique if unique is not None else None,spu_wait=stats('spu_critical_wait_ms'),spu_interp=stats('spu_interpreter_ms'),spu_native=stats('spu_native_ms'),cpu=stats('cpu_frame_ms'),gpu=stats('gpu_frame_ms'),present_wait=stats('present_wait_ms'),simulation=stats('simulation_dt_ms'))
    return dict(name=case['name'],target=target,settings=case.get('settings',{}),present=p,display=d,display_source=display_source,types=types,dropped=drop,drop_samples=len(drop_known),engine=engine,trace=[x for x in (displayed if d else presented) if x is not None],warnings=(["No display timings; present cadence is not proof of screen cadence."] if not d else [])+(["Short sample; capture at least 60 seconds per trial."] if (d or p)['seconds']<60 else []))

def compare(b,a):
    keys=set(b['settings'])|set(a['settings']); changed=[k for k in sorted(keys) if b['settings'].get(k)!=a['settings'].get(k)]
    out=dict(baseline=b['name'],trial=a['name'],changed=changed,verdict='Inconclusive',reason='')
    if len(changed)!=1 or b['target']!=a['target']:
        out['reason']='Change one setting only, with the same display target.';return out
    if not b['display'] or not a['display'] or b['display_source']!=a['display_source']:
        out['reason']='Comparable display timings required.';return out
    x,y=b['display'],a['display']; improvement=100*(x['p99']-y['p99'])/x['p99']; out['p99_improvement_pct']=round(improvement,2)
    if min(x['seconds'],y['seconds'])<60 or max(x['seconds'],y['seconds'])/min(x['seconds'],y['seconds'])>1.15:
        out['reason']='Capture at least 60 seconds per trial, with similar duration.';return out
    if improvement>=15 and y['jitter']<x['jitter'] and y['fps']>=.95*x['fps'] and y['late_pct']<=x['late_pct']:
        out['verdict']='Promising; repeat A/B/A';out['reason']=f"{changed[0]} change reduced p99 and jitter without a major FPS loss. Association, not root-cause proof."
    else: out['reason']='No clear pacing win under conservative thresholds; inspect traces and repeat.'
    return out

def esc(v):return html.escape(str(v))
def plot(a,budget):
    # Retain maxima in each bin so spikes are not erased by sampling.
    step=max(1,math.ceil(len(a)/850)); data=[max(a[i:i+step]) for i in range(0,len(a),step)]; top=max(max(data),budget*2,1); pts=' '.join(f'{20+820*i/max(1,len(data)-1):.1f},{145-125*v/top:.1f}' for i,v in enumerate(data)); y=145-125*budget/top
    return f'<svg viewBox="0 0 860 170" role="img" aria-label="Frame timing, peak per bin"><rect width="860" height="170" fill="#111b2a"/><path d="M20 {y} H840" stroke="#fbbf24" stroke-dasharray="5 5"/><polyline points="{pts}" stroke="#38bdf8" fill="none" stroke-width="1.5"/><text x="22" y="15" fill="white">{top:.1f} ms scale • peak per {step} sample(s)</text><text x="22" y="162" fill="white">Sample order → | gold = target budget</text></svg>'

def report(results,comparisons,out,synthetic=False):
    out.mkdir(parents=True,exist_ok=True); (out/'report.json').write_text(json.dumps(dict(synthetic=synthetic,runs=[{k:v for k,v in r.items() if k!='trace'} for r in results],comparisons=comparisons),indent=2),encoding='utf-8')
    h=['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>SAUD Frame Pacing Doctor</title><style>body{font:16px system-ui;background:#101723;color:#eef2f6;max-width:1100px;margin:32px auto;padding:0 20px}section{background:#1c2737;border-radius:12px;padding:20px;margin:18px 0}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:8px;border-bottom:1px solid #39475a}svg{width:100%;margin-top:12px}small{color:#abbacf}pre{white-space:pre-wrap}h1{color:#7dd3fc}</style><h1>SAUD Frame Pacing Doctor</h1><p>Display cadence • engine telemetry • controlled A/B trials</p>']
    if synthetic:h.append('<h2 style="color:#fbbf24">SYNTHETIC DEMO — NOT GAME MEASUREMENTS</h2>')
    for r in results:
        h.append(f'<section><h2>{esc(r["name"])}</h2><p>Target {r["target"]} FPS · {esc(r["settings"])}</p><table><tr><th>Stream</th><th>FPS</th><th>P95 ms</th><th>P99 ms</th><th>1% low FPS</th><th>Late %</th><th>Jitter ms</th><th>&gt;50 ms</th></tr>')
        for name,m in [('Present',r['present']),('Display',r['display'])]:
            if m:h.append('<tr><td>'+name+'</td>'+''.join(f'<td>{m[k]}</td>' for k in ('fps','p95','p99','low1','late_pct','jitter','spikes50'))+'</tr>')
        h.append('</table>'+plot(r['trace'],1000/r['target'])+f'<p>Frame types: {esc(r["types"])} · Dropped: {esc(r["dropped"])}</p><small>{esc(" ".join(r["warnings"]))}</small><pre>Engine: {esc(json.dumps(r["engine"],indent=2))}</pre></section>')
    h.append('<section><h2>Controlled comparisons</h2>')
    for c in comparisons:h.append(f'<p><b>{esc(c["trial"])} — {esc(c["verdict"])}</b><br>{esc(c["reason"])}<br>P99 improvement: {esc(c.get("p99_improvement_pct","N/A"))}%</p>')
    h.append('<p>Do not infer SPU bottlenecks from interpreter time alone; measure critical-path waits. Repeated simulation IDs are not proof of interpolated pixels. Refresh/VRR, shader compilation and CPU/GPU scheduling can also cause stutter.</p></section></html>');(out/'report.html').write_text(''.join(h),encoding='utf-8')

def run(manifest,out):
    cfg=json.loads(manifest.read_text(encoding='utf-8-sig')); results=[analyze(c,manifest.parent) for c in cfg['runs']]; assert results,'No runs'; comps=[compare(results[0],r) for r in results[1:]];report(results,comps,out,cfg.get('synthetic',False));return results,comps

def main():
    p=argparse.ArgumentParser();p.add_argument('manifest',type=Path,nargs='?');p.add_argument('--out',type=Path,default=Path('output'));p.add_argument('--open',action='store_true');a=p.parse_args()
    if not a.manifest:
        import tkinter as tk
        from tkinter import filedialog
        root=tk.Tk();root.withdraw(); f=filedialog.askopenfilename(title='Select capture manifest',filetypes=[('JSON','*.json')]);root.destroy()
        if not f:return
        a.manifest=Path(f)
    run(a.manifest,a.out);print(a.out/'report.html');
    if a.open:webbrowser.open((a.out/'report.html').resolve().as_uri())
if __name__=='__main__':main()
