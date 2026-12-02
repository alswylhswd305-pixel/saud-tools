"""S10 Deep Research Lab v2: branching, checkpoints, source reading, dead-end memory."""
from __future__ import annotations
import json, os, time, uuid

class DeepResearchLab:
    def __init__(self,root,search_fn=None,budget=12,trace=None):
        self.root=os.path.join(root,"research"); self.ckpt=os.path.join(self.root,"checkpoints"); os.makedirs(self.ckpt,exist_ok=True)
        self.search_fn=search_fn; self.budget=max(1,int(budget)); self.trace=trace
    def _path(self,rid): return os.path.join(self.ckpt,f"{rid}.json")
    def _save(self,rid,s):
        p=self._path(rid); tmp=p+".tmp"
        with open(tmp,"w",encoding="utf-8") as f:json.dump(s,f,ensure_ascii=False,indent=2)
        os.replace(tmp,p)
    def _load(self,rid):
        try:
            with open(self._path(rid),encoding="utf-8") as f:return json.load(f)
        except Exception:return {}
    def run(self,query,run_id=None):
        rid=run_id or ("run_"+time.strftime("%Y%m%d_%H%M%S")+"_"+uuid.uuid4().hex[:4]); s=self._load(rid)
        if s.get("done"):return s
        s.setdefault("query",query); s.setdefault("started_at",time.time()); s.setdefault("steps",0); s.setdefault("evidence_graph",[]); s.setdefault("dead_ends",[])
        s.setdefault("branches",self._branches(query))
        while s["steps"]<self.budget:
            b=self._next(s)
            if not b:break
            self._execute(b,s); s["steps"]+=1; self._save(rid,s)
        s["done"]=not any(b["status"]=="active" for b in s["branches"]) or s["steps"]>=self.budget
        s["finished_at"]=time.time() if s["done"] else None; self._save(rid,s); s["run_id"]=rid; return s
    def _branches(self,q):
        return [
            {"id":"main","query":q,"status":"active","score":1.0,"tries":0},
            {"id":"official","query":f"official documentation {q}","status":"active","score":0.9,"tries":0},
            {"id":"implementation","query":f"github implementation {q}","status":"active","score":0.8,"tries":0},
            {"id":"opposing","query":f"limitations problems alternatives {q}","status":"active","score":0.7,"tries":0},
        ]
    def _next(self,s):
        a=[b for b in s["branches"] if b["status"]=="active"]
        return max(a,key=lambda b:(b["score"],-b["tries"])) if a else None
    def _execute(self,b,s):
        b["tries"]+=1
        if self.trace:self.trace.emit("Deep Research", "SEARCH", b["id"], b["query"][:160], "green")
        if not self.search_fn:
            b["status"]="dead_end"; s["dead_ends"].append({"branch":b["id"],"reason":"no search backend"});return
        try:r=self.search_fn(b["query"])
        except Exception as e:
            b["status"]="dead_end";s["dead_ends"].append({"branch":b["id"],"reason":str(e)});return
        items=(r or {}).get("read_results") or (r or {}).get("results") or []
        if not items:
            b["status"]="dead_end";s["dead_ends"].append({"branch":b["id"],"reason":"no usable results"});return
        known={e.get("url") for e in s["evidence_graph"]}
        added=0
        for it in items:
            if it.get("url") in known:continue
            s["evidence_graph"].append({"branch":b["id"],"title":it.get("title"),"url":it.get("url"),"reliability":it.get("reliability","medium"),"excerpt":it.get("excerpt","")[:1200]});added+=1
        b["score"]=round(b["score"]+0.15*added,3)
        if b["tries"]>=2 or added<2:b["status"]="done"
    def resume(self,run_id):
        s=self._load(run_id);return self.run(s.get("query",""),run_id)
    def morning_brief(self,run_id):
        s=self._load(run_id);ev=s.get("evidence_graph",[]); high=[x for x in ev if x.get("reliability")=="high"]
        return {"run_id":run_id,"what_was_searched":[b["query"] for b in s.get("branches",[])],"discoveries":len(ev),"strong_evidence":high[:8],"dead_ends":s.get("dead_ends",[]),"uncertain":[e for e in ev if e.get("reliability")!="high"][:8],"needs_you":"Review uncertain items / approve next action" if ev else "No evidence collected"}
