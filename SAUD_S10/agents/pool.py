"""Micro-Swarm Agent Pool: many logical roles, few active workers."""
from __future__ import annotations
from core.resource_monitor import snapshot

class ResourceGovernor:
    def __init__(self,max_cap=8): self.max_cap=max(1,int(max_cap))
    def max_active_workers(self,user_away=True):
        cap=self.max_cap if user_away else max(2,self.max_cap//2); s=snapshot();workers=cap
        rp=s.get("ram_percent");cp=s.get("cpu_percent")
        if rp is not None:
            if rp>90:workers=1
            elif rp>82:workers=max(1,workers//3)
            elif rp>72:workers=max(2,workers//2)
        if cp is not None and cp>92:workers=max(1,workers-2)
        g=(s.get("gpus") or [])
        if g:
            gpu=g[0]; total=max(gpu.get("vram_total_mb",1),1); frac=gpu.get("vram_used_mb",0)/total
            if frac>0.94:workers=1
            elif frac>0.86:workers=max(2,workers//2)
        return max(1,min(workers,cap))

class AgentPool:
    def __init__(self,members,governor,user_away=True):
        self.members=members;self.governor=governor;self.active_limit=governor.max_active_workers(user_away);self.queue=list(members);self.active=[]
    def activate_next(self,trace=None):
        if self.queue:
            m=self.queue.pop(0);self.active.append(m);m.set_status("Thinking",trace);return m
        return None
    def fail(self,member,trace=None):
        if not member:return
        if member in self.active:self.active.remove(member)
        member.set_status("Failed",trace)
    def done(self,member,trace=None):
        if not member:return
        if member in self.active:self.active.remove(member)
        member.set_status("Done",trace)
