"""S10 Core Orchestrator v2.
User -> Goal Lock -> Router -> Planner -> Dynamic Council -> Tools -> Evidence -> Guards -> Judge -> Memory/Growth.
"""
from __future__ import annotations
import json, os, re, time, uuid
from core.events import TraceLog
from core.permissions import PermissionManager, PermissionDenied, ApprovalRequired
from core.llm import get_adapter
from core.model_router import ModelScoreboard, ModelRouter
from core.guards import SecurityGuard, CodeGuard, MemoryGuard, ResourceGuard, AnswerGuard, Judge
from agents.council import DynamicCouncil
from agents.pool import AgentPool, ResourceGovernor
from agents.deliberation import CouncilDeliberator
from tools.registry import ToolRegistry
from tools.file_tools import safe_read, safe_write
from tools.python_tool import run_python
from tools.terminal_tool import run_terminal
from tools.search_tool import S10Search
from memory.vault import MemoryVault
from skills.forge import SkillForge
from learning.growth import GrowthEngine


def route_intent(task):
    t=task.lower()
    if any(k in t for k in ("بحث عميق","deep research","وانا نايم","وأنا نايم","while i sleep")):return "deep_research"
    if any(k in t for k in ("search","بحث","research","find online","ابحث","internet","الانترنت")):return "research"
    if any(k in t for k in ("code","python","برمج","script","function","bug","كود")):return "code"
    if any(k in t for k in ("translate","ترجم","translation","تعريب")):return "translate"
    if any(k in t for k in ("file","ملف","write","اكتب","read","اقرأ",".txt",".py",".json")):return "file"
    return "chat"


def plan_steps(task,intent):
    low=task.lower();steps=[]
    if intent=="deep_research":return [{"type":"start_deep_research","query":task,"budget":12,"requires_source":True}]
    if intent=="file":
        marker=" with content "
        if marker in task:
            path,_,content=task.partition(marker);fname=re.sub(r"(?i)^\s*write\s+","",path).replace("اكتب","").strip()
            if fname:steps.append({"type":"write_file","path":fname,"content":content})
        elif "read" in low or "اقرأ" in task:
            fname=task.split()[-1];steps.append({"type":"read_file","path":fname})
    if intent=="code" or "```" in task:
        m=re.search(r"```(?:python)?\s*\n(.*?)```",task,re.S|re.I);code=m.group(1) if m else None
        if code is None and "run python" in low:code=task.lower().split("run python",1)[1].strip()
        if code:steps.append({"type":"run_python","code":code})
    if intent=="research":
        q=task
        for k in ("search","ابحث","research","find online","about"):q=q.replace(k,"")
        steps.append({"type":"web_research","query":q.strip() or task,"requires_source":True})
    if not steps:steps.append({"type":"answer","question":task})
    return steps

class S10Core:
    def __init__(self,root,config=None):
        self.root=os.path.abspath(root);cfgp=os.path.join(self.root,"config","s10_config.json")
        with open(cfgp,encoding="utf-8") as f:self.config=json.load(f)
        if config:self.config.update(config)
        self.trace=TraceLog(self.root);self.perms=PermissionManager(self.config.get("permissions_level",2));self.llm=get_adapter(self.config)
        self.scoreboard=ModelScoreboard(self.root);self.router=ModelRouter(self.scoreboard,{getattr(self.llm,"name","local"):self.llm})
        self.registry=ToolRegistry(self.root);self.vault=MemoryVault(self.root,MemoryGuard());self.forge=SkillForge(self.root);self.growth=GrowthEngine(self.root)
        self.ws=os.path.join(self.root,self.config.get("workspace","workspaces/default"));os.makedirs(self.ws,exist_ok=True)
        self.backups=os.path.join(self.root,"backups","auto");self.guards={"security":SecurityGuard(),"code":CodeGuard()};self.evidence=[]

    def run(self,task,project="default"):
        started=time.time();tid=uuid.uuid4().hex[:8];intent=route_intent(task);self.evidence=[]
        self.trace.set_current_task(tid,task,"running");self.trace.emit("Core","GOAL LOCK",f"task {tid}",task[:160],"green")
        council=DynamicCouncil.for_intent(intent if intent!="deep_research" else "research")
        pool=AgentPool(council,ResourceGovernor(self.config.get("max_active_workers",8)),user_away=self.config.get("autonomous_mode",False))
        ok,_=ResourceGuard(pool).check()
        if not ok:return self._finish_failure(tid,intent,started,"no resource capacity")
        # Explicit/complex council discussion uses the same big model sequentially, not N model copies.
        if any(k in task.lower() for k in ("majlis","مجلس","ناقشوا","discuss together")) and getattr(self.llm,"available",False):
            CouncilDeliberator(self.root,self.llm,self.trace).deliberate(task,[m.role for m in council],max_roles=min(6,len(council)))
        plan=plan_steps(task,intent);self.trace.emit("Planner","PLAN",intent,f"{len(plan)} step(s)","green")
        results=[]
        try:
            for step in plan:
                if self.trace.get_command()=="STOP":
                    results.append({"type":"stop","status":"yellow","error":"stopped by user"});break
                while self.trace.get_command()=="PAUSE":time.sleep(0.4)
                member=pool.activate_next(self.trace);agent=member.role if member else "Core"
                r=self._execute_step(step,agent);results.append(r)
                if member:
                    (pool.fail if r.get("status")=="red" else pool.done)(member,self.trace)
                if r.get("status")=="red":break
        except PermissionDenied as e:
            self.trace.emit("Approval Gate","BLOCKED",str(e),"","red");self.trace.set_current_task(tid,task,"blocked")
            self.growth.record(intent,False,time.time()-started,str(e));return {"status":"red","error":str(e),"verdict":"PERMISSION DENIED","task_id":tid}
        except ApprovalRequired as a:
            self.trace.set_current_task(tid,task,"waiting_approval");return {"status":"yellow","waiting_approval":a.req_id,"description":a.description,"task_id":tid}
        assessment=AnswerGuard().assess(results);judge=Judge().decide([assessment],self.evidence)
        for m in council:m.rest();self.trace.set_agent_status(m.name,m.role,"Sleeping")
        success=assessment["verdict"]!="BLOCKED"
        if success:
            self.vault.add("successful_solutions",f"task={tid}: {task[:300]}",source="s10",project=project,confidence=assessment["confidence"]);self.forge.observe(intent,True,task[:300])
        else:self.vault.add("failure_memory",f"task={tid}: {task[:240]} | {assessment['reason'][:240]}",source="s10",project=project,confidence="high")
        self.growth.record(intent,success,time.time()-started,assessment["reason"] if not success else "")
        if getattr(self.llm,"available",False) and getattr(self.llm,"last_latency_s",None):
            self.scoreboard.record(getattr(self.llm,"name","local"),{"code":"coding","translate":"translation","research":"research"}.get(intent,intent),1.0 if success else 0.0,self.llm.last_latency_s)
        self.trace.emit("Judge",judge["decision"],judge["based_on"],assessment["reason"],"green" if judge["decision"].startswith("APPROVE") else "yellow")
        status={"APPROVE":"green","APPROVE WITH REVIEW":"yellow","NEEDS USER REVIEW":"yellow","REJECT":"red"}.get(judge["decision"],"yellow")
        self.trace.set_current_task(tid,task,"done" if status!="red" else "failed")
        return {"status":status,"verdict":judge["decision"],"assessment":assessment,"steps":results,"task_id":tid,"intent":intent,"elapsed_s":round(time.time()-started,2)}

    def _finish_failure(self,tid,intent,started,error):
        self.trace.emit("Resource Guard","STOP",error,"","red");self.trace.set_current_task(tid,"","failed");self.growth.record(intent,False,time.time()-started,error);return {"status":"red","error":error,"task_id":tid}

    def _execute_step(self,step,agent):
        t=step["type"];self.trace.set_agent_status(agent,agent,self._status_for(t),step.get("query") or step.get("path") or "")
        self.trace.emit(agent,t.upper(),"planned step",(step.get("query") or step.get("path") or "")[:160],"green")
        for g in (self.guards["security"],self.guards["code"]):
            ok,msg=g.check(step)
            if not ok:self.trace.emit(g.__class__.__name__,"BLOCKED",msg,"","red");return {"type":t,"status":"red","error":msg}
        try:
            if t=="write_file":
                target=os.path.join(self.ws,step["path"]);self.perms.require(3 if os.path.exists(target) else 2,f"write {step['path']}",self.trace)
                out=safe_write(self.ws,step["path"],step["content"],self.backups);path=out["path"] if isinstance(out,dict) else out
                self.registry.record_use("filesystem",True);self.trace.emit(agent,"WROTE FILE",step["path"],"backup created" if isinstance(out,dict) else "new file","green");return {"type":t,"status":"green","path":path,"backup":out.get("backup") if isinstance(out,dict) else None}
            if t=="read_file":
                self.perms.require(1);content=safe_read(self.ws,step["path"]);self.registry.record_use("filesystem",True);return {"type":t,"status":"green","content":content}
            if t=="run_python":
                self.perms.require(2);res=run_python(step["code"],os.path.join(self.root,"sandbox"));self.registry.record_use("python",res["ok"]);return {"type":t,"status":"green" if res["ok"] else "red",**res}
            if t=="terminal":
                self.perms.require(2);res=run_terminal(step["command"],self.ws);self.registry.record_use("terminal",res["ok"]);return {"type":t,"status":"green" if res["ok"] else "red",**res}
            if t=="web_research":
                self.perms.require(1);s=S10Search(self.root);res=s.research(step["query"],reason="orchestrated research",agent=agent,read_pages=3)
                if not res.get("ok"):self.registry.record_use("search",False);return {"type":t,"status":"yellow","error":res.get("error","search failed")}
                for r in res.get("results",[]):self.evidence.append({"url":r["url"],"title":r["title"],"reliability":r["reliability"]})
                self.registry.record_use("search",True)
                answer=None
                if getattr(self.llm,"available",False) and res.get("read_results"):
                    src="\n\n".join(f"SOURCE {i+1}: {x['url']}\n{x.get('excerpt','')[:2200]}" for i,x in enumerate(res["read_results"]))
                    answer=self.llm.chat([{"role":"system","content":"Summarize only what the supplied sources support. Mention uncertainty. Do not invent facts."},{"role":"user","content":f"Question: {step['query']}\n\n{src}"}],max_tokens=1000)
                return {"type":t,"status":"green","results":res["results"],"answer":answer}
            if t=="start_deep_research":
                self.perms.require(1);from research.manager import ResearchManager
                job=ResearchManager(self.root,self.trace).start(step["query"],step.get("budget",12));self.registry.record_use("deep_research",True);return {"type":t,"status":"green","background_job":job}
            if t=="answer":
                if not getattr(self.llm,"available",False):return {"type":t,"status":"yellow","error":"LM Studio is not running or no model is loaded","answer":None}
                adapter=self.router.route("arabic" if any('\u0600'<=c<='\u06ff' for c in step["question"]) else "accuracy")
                ans=adapter.chat([{"role":"system","content":"You are S10. Give a concise useful answer. Do not claim tools were used unless they were actually used."},{"role":"user","content":step["question"]}],max_tokens=1200)
                return {"type":t,"status":"green","answer":ans,"model":getattr(adapter,"name","local")}
        except (PermissionDenied, ApprovalRequired):
            raise
        except Exception as e:
            self.registry.record_use({"web_research":"search","run_python":"python","write_file":"filesystem","read_file":"filesystem"}.get(t,t),False)
            return {"type":t,"status":"red","error":str(e)}
        return {"type":t,"status":"red","error":f"unknown step: {t}"}

    @staticmethod
    def _status_for(t):
        return {"web_research":"Searching","start_deep_research":"Searching","read_file":"Reading","write_file":"Coding","run_python":"Testing","terminal":"Testing","answer":"Thinking"}.get(t,"Thinking")
