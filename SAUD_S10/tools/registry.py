"""Central Tool Registry with explicit trust/permission metadata."""
from __future__ import annotations
import json, os, time
from dataclasses import dataclass, asdict

@dataclass
class Tool:
    name:str; version:str; source:str; purpose:str; permissions:int; trusted:bool=True
    last_test:str=""; last_success:str=""; failures:int=0; alternative:str=""; enabled:bool=True

class ToolRegistry:
    def __init__(self,root):
        self.path=os.path.join(root,"tools","registry.json");os.makedirs(os.path.dirname(self.path),exist_ok=True)
        self.tools={}; self._load_or_defaults()
    def _load_or_defaults(self):
        try:
            if os.path.exists(self.path):
                with open(self.path,encoding="utf-8") as f:
                    for t in json.load(f):
                        # forward-compatible defaults
                        t.setdefault("enabled",True); self.tools[t["name"]]=Tool(**t)
        except Exception:self.tools={}
        defaults=[
            Tool("filesystem","2.0","builtin","Workspace-confined read/write with backups",2),
            Tool("python","2.0","builtin","Restricted AST-policy Python runner (not OS sandbox)",2),
            Tool("terminal","2.0","builtin","Restricted read-only terminal allowlist",2),
            Tool("browser","2.0","builtin","Read public text pages only",1),
            Tool("search","2.0","builtin","S10 AI Search with transparent history",1),
            Tool("deep_research","2.0","builtin","Background branching research",1),
            Tool("translation","1.0","builtin","Translation workflows",1),
            Tool("ocr","0.1","builtin","OCR placeholder",2, trusted=False, enabled=False),
        ]
        for t in defaults:
            self.tools.setdefault(t.name,t)
        self.save()
    def save(self):
        with open(self.path,"w",encoding="utf-8") as f:json.dump([asdict(t) for t in self.tools.values()],f,ensure_ascii=False,indent=2)
    def get(self,name):return self.tools.get(name)
    def record_use(self,name,ok):
        t=self.tools.get(name)
        if not t:return
        now=time.strftime("%Y-%m-%d %H:%M:%S");t.last_test=now
        if ok:t.last_success=now
        else:t.failures+=1
        self.save()
