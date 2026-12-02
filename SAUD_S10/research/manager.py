"""Background research jobs that continue while AI Eyes is open."""
from __future__ import annotations
import json, os, threading, time, uuid
from research.lab import DeepResearchLab
from tools.search_tool import S10Search

class ResearchManager:
    def __init__(self,root,trace=None):
        self.root=root; self.trace=trace; self.dir=os.path.join(root,"research","jobs"); os.makedirs(self.dir,exist_ok=True); self.lock=threading.Lock()
    def _p(self,jid):return os.path.join(self.dir,jid+".json")
    def _save(self,j):
        with self.lock:
            tmp=self._p(j["id"])+".tmp"
            with open(tmp,"w",encoding="utf-8") as f:json.dump(j,f,ensure_ascii=False,indent=2)
            os.replace(tmp,self._p(j["id"]))
    def start(self,query,budget=10):
        j={"id":uuid.uuid4().hex[:10],"query":query,"budget":int(budget),"status":"queued","created_at":time.time(),"result":None};self._save(j)
        threading.Thread(target=self._worker,args=(j,),daemon=True).start();return j
    def _worker(self,j):
        j["status"]="running";j["started_at"]=time.time();self._save(j)
        try:
            s=S10Search(self.root); lab=DeepResearchLab(self.root,search_fn=lambda q:s.research(q,agent="Deep Research",reason=j["query"],read_pages=3),budget=j["budget"],trace=self.trace)
            state=lab.run(j["query"],run_id="job_"+j["id"]); j["result"]={"state":state,"brief":lab.morning_brief("job_"+j["id"])};j["status"]="done"
        except Exception as e:j["status"]="failed";j["error"]=str(e)
        j["finished_at"]=time.time();self._save(j)
    def list(self,limit=20):
        out=[]
        for n in sorted(os.listdir(self.dir))[-limit:]:
            if n.endswith(".json"):
                try:
                    with open(os.path.join(self.dir,n),encoding="utf-8") as f:out.append(json.load(f))
                except Exception:pass
        return out
