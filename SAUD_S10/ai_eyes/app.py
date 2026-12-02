"""AI EYES v2 — live S10 dashboard + local task/research control plane."""
from __future__ import annotations
import json, os, sys, threading, time, webbrowser
from flask import Flask, jsonify, request, render_template_string
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));sys.path.insert(0,ROOT)
from core.events import TraceLog
from core.resource_monitor import snapshot
from core.task_queue import TaskQueue
from core.llm import get_adapter
from tools.search_tool import S10Search
from research.manager import ResearchManager

app=Flask(__name__);trace=TraceLog(ROOT);queue=TaskQueue(ROOT);research=ResearchManager(ROOT,trace)
_worker_started=False

HTML=r'''<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>S10 AI EYES</title>
<style>
body{background:#090d14;color:#e6edf7;font-family:Segoe UI,Tahoma,Arial;margin:0}.top{padding:14px 18px;background:#101722;border-bottom:1px solid #243044;display:flex;justify-content:space-between}.brand{font-weight:700}.wrap{display:grid;grid-template-columns:460px 1fr;gap:18px;padding:18px}.ring{position:relative;width:430px;height:430px;border:1px dashed #3a4a62;border-radius:50%;margin:auto}.core{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:120px;height:120px;border-radius:50%;background:#173f8a;display:flex;align-items:center;justify-content:center;text-align:center;font-weight:700;box-shadow:0 0 26px #173f8a}.agent{position:absolute;width:92px;height:92px;border-radius:50%;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;font-size:11px;border:2px solid #41516a;background:#111a27;transform:translate(-50%,-50%);padding:3px}.Sleeping{opacity:.45}.Thinking,.Searching,.Reading,.Coding,.Testing{box-shadow:0 0 18px currentColor}.Done{border-color:#2ecf73}.Failed{border-color:#ff5b5b}.panel{min-width:0}.card{background:#0f1723;border:1px solid #243044;border-radius:10px;padding:12px;margin-bottom:12px}.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}button{background:#172234;color:#e6edf7;border:1px solid #33445f;border-radius:7px;padding:8px 12px;cursor:pointer}button:hover{background:#223149}input,textarea{background:#0a111c;color:#fff;border:1px solid #33445f;border-radius:7px;padding:9px;box-sizing:border-box}textarea{width:100%;min-height:76px}.trace{font-family:Consolas,monospace;font-size:12px;max-height:310px;overflow:auto}.tr{padding:5px 2px;border-bottom:1px solid #1d2838}.green{color:#2ecf73}.yellow{color:#f5c451}.red{color:#ff6464}.muted{color:#91a0b5;font-size:12px}.grid{display:grid;grid-template-columns:repeat(4,minmax(110px,1fr));gap:8px}.metric{background:#0b121d;padding:8px;border-radius:7px}.searchlog{max-height:180px;overflow:auto;font-size:12px}.pill{display:inline-block;padding:3px 7px;border:1px solid #33445f;border-radius:99px;margin:2px;font-size:11px}@media(max-width:900px){.wrap{grid-template-columns:1fr}.ring{width:340px;height:340px}.grid{grid-template-columns:repeat(2,1fr)}}
</style></head><body><div class="top"><div class="brand">👁 S10 AI EYES v2 — Majlis Saud</div><div id="model" class="muted"></div></div><div class="wrap"><div><div class="ring"><div class="core">S10<br>CORE<div id="coreStatus" class="muted"></div></div></div><div class="card"><b>الموارد</b><div class="grid" id="resources"></div></div></div><div class="panel">
<div class="card"><b>أرسل مهمة إلى S10</b><textarea id="task" placeholder="مثال: ابحث عن أفضل طريقة... أو اكتب ملف... أو مجلس ناقشوا..."></textarea><div class="row"><button onclick="submitTask('normal')">▶ تشغيل</button><button onclick="submitTask('deep')">🔎 بحث عميق بالخلفية</button><span class="muted">المهام الحساسة تبقى عند Approval Gate.</span></div></div>
<div class="card"><div class="row"><button onclick="cmd('PAUSE')">⏸ PAUSE</button><button onclick="cmd('RESUME')">▶ RESUME</button><button onclick="cmd('STOP')">⏹ STOP</button><button onclick="cmd('ROLLBACK')">↩ ROLLBACK</button><span>Permission:</span>{% for l in range(6) %}<button onclick="perm({{l}})" {% if l==plevel %}style="border-color:#2ecf73"{% endif %}>{{l}}</button>{% endfor %}</div><div id="pending"></div></div>
<div class="card"><b>Current / Queue</b><div id="tasks" class="muted"></div></div>
<div class="card"><b>Action Trace</b><div class="trace" id="trace"></div></div>
<div class="card"><b>S10 AI Search — ماذا بحث الذكاء ولماذا؟</b><div class="searchlog" id="searchlog"></div></div>
<div class="card"><b>Deep Research Jobs</b><div id="research" class="muted"></div></div>
</div></div>
<script>
function esc(s){return (s??'').toString().replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#039;'}[c]));}
function polar(i,n,r){let a=2*Math.PI*i/n-Math.PI/2;return [50+r*Math.cos(a),50+r*Math.sin(a)];}
function drawRing(agents){const ring=document.querySelector('.ring');ring.querySelectorAll('.agent').forEach(e=>e.remove());const names=Object.keys(agents||{}),n=names.length||1;names.forEach((name,i)=>{const a=agents[name],[x,y]=polar(i,n,39);let d=document.createElement('div');d.className='agent '+a.status.replace(' Approval','');d.style.left=x+'%';d.style.top=y+'%';d.innerHTML='<b>'+esc(name)+'</b><span>'+esc(a.status)+'</span><small>'+esc(a.detail||'')+'</small>';ring.appendChild(d);});}
function metric(k,v){return `<div class="metric"><b>${esc(k)}</b><div>${esc(v??'-')}</div></div>`}
async function refresh(){let s=await (await fetch('/api/state')).json();drawRing(s.agents||{});document.getElementById('coreStatus').textContent=s.current_task?.status||'idle';let r=s.resources||{};let gpu=(r.gpus||[])[0]||{};document.getElementById('resources').innerHTML=metric('CPU',r.cpu_percent!=null?r.cpu_percent+'%':'-')+metric('RAM',r.ram_percent!=null?r.ram_percent+'%':'-')+metric('VRAM',gpu.vram_used_mb!=null?gpu.vram_used_mb+' / '+gpu.vram_total_mb+' MB':'-')+metric('GPU',gpu.gpu_percent!=null?gpu.gpu_percent+'%':'-');document.getElementById('model').textContent=(s.model?.available?'LM Studio: '+s.model.model:'LM Studio: غير متصل');let t=document.getElementById('trace');t.innerHTML=(s.trace_tail||[]).slice().reverse().map(x=>`<div class="tr"><span class="${x.status}">●</span> <b>${esc(x.agent)}</b> [${esc(x.action)}] ${esc(x.reason)} → ${esc(x.result)}</div>`).join('');let p=await (await fetch('/api/approvals')).json();document.getElementById('pending').innerHTML=(p.pending||[]).map(x=>`<div class="tr yellow">⏳ ${esc(x.description)} (L${x.level}) <button onclick="decide('${x.id}','approved')">✔ APPROVE</button><button onclick="decide('${x.id}','rejected')">✘ REJECT</button></div>`).join('');document.getElementById('tasks').innerHTML=(s.tasks||[]).slice().reverse().map(x=>`<div class="tr"><span class="pill">${esc(x.status)}</span> ${esc(x.task)} ${x.result?'<br><small>'+esc(JSON.stringify(x.result).slice(0,400))+'</small>':''}</div>`).join('')||'لا توجد مهام';document.getElementById('searchlog').innerHTML=(s.search_history||[]).slice().reverse().map(x=>`<div class="tr"><b>${esc(x.agent||'Search')}</b> ${esc(x.action)} — ${esc(x.query||x.url||'')}<br><small>${esc(x.reason||'')}</small></div>`).join('')||'لا يوجد بحث بعد';document.getElementById('research').innerHTML=(s.research_jobs||[]).slice().reverse().map(x=>`<div class="tr"><span class="pill">${esc(x.status)}</span> ${esc(x.query)} ${x.result?.brief?'<br><small>discoveries: '+esc(x.result.brief.discoveries)+'</small>':''}</div>`).join('')||'لا توجد وظائف بحث';}
async function submitTask(mode){let q=document.getElementById('task').value.trim();if(!q)return;if(mode==='deep'){await fetch('/api/research/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({query:q,budget:12})});}else{await fetch('/api/tasks',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({task:q})});}document.getElementById('task').value='';refresh();}
async function cmd(c){await fetch('/api/command',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:c})});refresh();}async function decide(id,d){await fetch('/api/decide',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:id,d:d})});refresh();}async function perm(l){await fetch('/api/perm',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({level:l})});location.reload();}setInterval(refresh,1200);refresh();
</script></body></html>'''

def _config():
    with open(os.path.join(ROOT,"config","s10_config.json"),encoding="utf-8") as f:return json.load(f)

def worker_loop():
    while True:
        try:
            item=queue.claim_next()
            if not item:time.sleep(.5);continue
            from core.orchestrator import S10Core
            trace.set_command("RUN")
            try:r=S10Core(ROOT).run(item["task"],item.get("project","default")); queue.finish(item["id"],r,"done" if r.get("status")!="red" else "failed")
            except Exception as e:queue.finish(item["id"],{"error":str(e)},"failed");trace.emit("Worker","TASK CRASH",item["task"][:120],str(e)[:180],"red")
        except Exception:time.sleep(1)

def ensure_worker():
    global _worker_started
    if not _worker_started:
        threading.Thread(target=worker_loop,daemon=True).start();_worker_started=True

@app.route('/')
def index():ensure_worker();return render_template_string(HTML,plevel=_config().get("permissions_level",2))
@app.route('/api/state')
def state():
    ensure_worker();s=trace.read_state();s["resources"]=snapshot();lm=get_adapter(_config());s["model"]={"available":getattr(lm,"available",False),"model":getattr(lm,"model",None),"models":getattr(lm,"models",[])};s["tasks"]=queue.list();s["search_history"]=S10Search(ROOT).history_tail();s["research_jobs"]=research.list();return jsonify(s)
@app.route('/api/tasks',methods=['POST'])
def tasks_add():
    d=request.get_json(force=True) or {};task=(d.get("task") or "").strip()
    if not task:return jsonify({"ok":False,"error":"empty task"}),400
    return jsonify({"ok":True,"task":queue.add(task,d.get("project","default"))})
@app.route('/api/research/start',methods=['POST'])
def research_start():
    d=request.get_json(force=True) or {};q=(d.get("query") or "").strip()
    if not q:return jsonify({"ok":False,"error":"empty query"}),400
    return jsonify({"ok":True,"job":research.start(q,int(d.get("budget",12)))})
@app.route('/api/approvals')
def approvals():return jsonify(trace._read_json(trace.approvals_path,{"pending":[],"decisions":{}}))
@app.route('/api/command',methods=['POST'])
def command():
    a=(request.get_json(force=True) or {}).get("action")
    if a=="ROLLBACK":
        from self_improve import SelfImprovement
        snapdir=os.path.join(ROOT,"backups","snapshots")
        snaps=sorted([x for x in os.listdir(snapdir) if os.path.isfile(os.path.join(snapdir,x))], key=lambda n: os.path.getmtime(os.path.join(snapdir,n))) if os.path.isdir(snapdir) else []
        if snaps:
            latest=snaps[-1]
            rel=latest.rsplit(".",1)[0].replace("__",os.sep)
            out=SelfImprovement(ROOT).rollback(rel)
            trace.emit("AI Eyes","ROLLBACK",rel,json.dumps(out,ensure_ascii=False)[:180],"green" if out.get("rolled_back") else "red")
        else:
            trace.emit("AI Eyes","ROLLBACK","user button","no self-improvement snapshot exists","yellow")
    elif a in ("PAUSE","RESUME","STOP"):
        trace.set_command("RUN" if a=="RESUME" else a);trace.emit("AI Eyes",a,"user button","","yellow")
    return jsonify({"ok":True})
@app.route('/api/decide',methods=['POST'])
def decide():
    d=request.get_json(force=True);trace.decide(d["id"],d["d"]);trace.emit("AI Eyes","DECISION",f"{d['id']} -> {d['d']}","","green" if d["d"]=="approved" else "red");return jsonify({"ok":True})
@app.route('/api/perm',methods=['POST'])
def perm():
    l=max(0,min(5,int((request.get_json(force=True) or {})["level"])));p=os.path.join(ROOT,"config","s10_config.json");c=_config();c["permissions_level"]=l
    with open(p,"w",encoding="utf-8") as f:json.dump(c,f,ensure_ascii=False,indent=2)
    trace.emit("Dashboard","PERMISSION CHANGE",f"level -> {l}","","yellow");return jsonify({"ok":True,"level":l})

if __name__=='__main__':
    ensure_worker();print('AI EYES v2 on http://127.0.0.1:5000');app.run(host='127.0.0.1',port=5000,threaded=True,use_reloader=False)
