"""Model Router + Scoreboard. New adapters can be added without rebuilding S10."""
from __future__ import annotations
import json, os, time
METRICS=["coding","arabic","translation","planning","research","tool_use","accuracy","speed","vram_cost","ram_cost"]
class ModelScoreboard:
    def __init__(self,root): self.path=os.path.join(root,"config","model_scoreboard.json"); self.scores=self._load()
    def _load(self):
        try:
            if os.path.exists(self.path):
                with open(self.path,encoding="utf-8") as f:return json.load(f)
        except Exception: pass
        return {}
    def save(self):
        os.makedirs(os.path.dirname(self.path),exist_ok=True)
        with open(self.path,"w",encoding="utf-8") as f:json.dump(self.scores,f,ensure_ascii=False,indent=2)
    def record(self,model,task_type,score,latency_s):
        e=self.scores.setdefault(model,{m:0 for m in METRICS}); key=task_type if task_type in METRICS else "accuracy"
        e[key]=round(e.get(key,0)*0.7+float(score)*0.3,3); e["speed"]=round(float(latency_s),3); e["last_used"]=time.time(); self.save()
    def best_for(self,task_type):
        c=[(m,s.get(task_type,0)) for m,s in self.scores.items()]
        return max(c,key=lambda x:x[1])[0] if c else None
class ModelRouter:
    def __init__(self,scoreboard,adapters): self.scoreboard=scoreboard; self.adapters=adapters
    def route(self,task_type):
        best=self.scoreboard.best_for(task_type)
        if best in self.adapters and getattr(self.adapters[best],"available",False): return self.adapters[best]
        for a in self.adapters.values():
            if getattr(a,"available",False): return a
        return next(iter(self.adapters.values()),None)
