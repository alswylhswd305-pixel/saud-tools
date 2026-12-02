"""S10 Action Trace — public action trace, not hidden chain-of-thought."""
from __future__ import annotations
import json, os, threading, time
from dataclasses import dataclass, asdict

STATUS_COLORS={"green":"Verified / Passed","yellow":"Uncertain / Needs Review","red":"Error / Conflict / Blocked"}
@dataclass
class ActionTrace:
    ts:float; agent:str; action:str; reason:str; result:str; status:str

class TraceLog:
    def __init__(self,root):
        self.root=root;self.path=os.path.join(root,"logs","trace.jsonl");self.state_path=os.path.join(root,"logs","s10_state.json");self.approvals_path=os.path.join(root,"logs","approvals.json")
        self.lock=threading.RLock();os.makedirs(os.path.dirname(self.path),exist_ok=True)
        if not os.path.exists(self.approvals_path):self._write_json(self.approvals_path,{"pending":[],"decisions":{}})
    def _read_json(self,path,default):
        try:
            with open(path,encoding="utf-8") as f:return json.load(f)
        except Exception:return default
    def _write_json(self,path,obj):
        os.makedirs(os.path.dirname(path),exist_ok=True);tmp=path+".tmp"
        with open(tmp,"w",encoding="utf-8") as f:json.dump(obj,f,ensure_ascii=False,indent=2)
        os.replace(tmp,path)
    def emit(self,agent,action,reason,result,status):
        t=ActionTrace(time.time(),agent,action,reason,result,status)
        with self.lock:
            with open(self.path,"a",encoding="utf-8") as f:f.write(json.dumps(asdict(t),ensure_ascii=False)+"\n")
            s=self.read_state();tail=s.get("trace_tail",[]);tail.append(asdict(t));s["trace_tail"]=tail[-100:];self._write_json(self.state_path,s)
    def read_state(self):return self._read_json(self.state_path,{"command":"RUN","agents":{},"trace_tail":[],"current_task":None})
    def set_command(self,cmd):
        with self.lock:s=self.read_state();s["command"]=cmd;self._write_json(self.state_path,s)
    def get_command(self):return self.read_state().get("command","RUN")
    def set_current_task(self,task_id=None,text=None,status=None):
        with self.lock:
            s=self.read_state();s["current_task"]={"id":task_id,"text":text,"status":status,"ts":time.time()} if task_id else None;self._write_json(self.state_path,s)
    def set_agent_status(self,name,role,status,detail=""):
        with self.lock:
            s=self.read_state();s.setdefault("agents",{})[name]={"role":role,"status":status,"detail":detail,"ts":time.time()};self._write_json(self.state_path,s)
    def request_approval(self,req_id,description,level):
        with self.lock:
            a=self._read_json(self.approvals_path,{"pending":[],"decisions":{}})
            if not any(p.get("id")==req_id for p in a["pending"]):a["pending"].append({"id":req_id,"description":description,"level":level,"ts":time.time()})
            self._write_json(self.approvals_path,a)
    def approval_decision(self,req_id):return self._read_json(self.approvals_path,{"pending":[],"decisions":{}}).get("decisions",{}).get(req_id)
    def decide(self,req_id,decision):
        with self.lock:
            a=self._read_json(self.approvals_path,{"pending":[],"decisions":{}});a["decisions"][req_id]=decision;a["pending"]=[p for p in a["pending"] if p.get("id")!=req_id];self._write_json(self.approvals_path,a)
