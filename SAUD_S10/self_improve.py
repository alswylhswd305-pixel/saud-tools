"""Safe Self-Improvement pipeline.
Candidates are validated in a shadow copy before stable files are touched.
"""
from __future__ import annotations
import json, os, shutil, subprocess, sys, tempfile, time

class SelfImprovement:
    def __init__(self,root):
        self.root=os.path.abspath(root);self.snap=os.path.join(self.root,"backups","snapshots");self.meta_p=os.path.join(self.root,"backups","improvements.json")
        os.makedirs(self.snap,exist_ok=True);self.meta=self._load_meta()
    def _load_meta(self):
        try:
            if os.path.exists(self.meta_p):
                with open(self.meta_p,encoding="utf-8") as f:return json.load(f)
        except Exception:pass
        return {"proposals":[]}
    def _save_meta(self):
        os.makedirs(os.path.dirname(self.meta_p),exist_ok=True)
        with open(self.meta_p,"w",encoding="utf-8") as f:json.dump(self.meta,f,ensure_ascii=False,indent=2)
    def _safe_rel(self,rel):
        full=os.path.realpath(os.path.join(self.root,rel));root=os.path.realpath(self.root)
        if os.path.commonpath([root,full])!=root:raise ValueError("path escapes S10 root")
        return full
    def snapshot(self,rel_path):
        src=self._safe_rel(rel_path)
        if not os.path.isfile(src):raise FileNotFoundError(src)
        stamp=time.strftime("%Y%m%d_%H%M%S");dst=os.path.join(self.snap,f"{rel_path.replace(os.sep,'__')}.{stamp}");os.makedirs(os.path.dirname(dst),exist_ok=True);shutil.copy2(src,dst);return dst
    def propose(self,rel_path,patch_content,description):
        src=self._safe_rel(rel_path)
        if not os.path.isfile(src):raise FileNotFoundError(src)
        pid=time.strftime("%Y%m%d_%H%M%S")+"_"+str(len(self.meta["proposals"]))
        cand_dir=os.path.join(self.root,"sandbox","candidates");os.makedirs(cand_dir,exist_ok=True);cand=os.path.join(cand_dir,pid+"_"+os.path.basename(rel_path))
        with open(cand,"w",encoding="utf-8") as f:f.write(patch_content)
        p={"id":pid,"file":rel_path,"description":description,"status":"candidate","benchmark":None,"candidate":os.path.relpath(cand,self.root),"validation":None}
        self.meta["proposals"].append(p);self._save_meta();return p
    def _copy_shadow(self):
        td=tempfile.mkdtemp(prefix="s10_shadow_")
        ignore=shutil.ignore_patterns(".venv","__pycache__","*.pyc","backups","logs","tasks")
        dst=os.path.join(td,"S10");shutil.copytree(self.root,dst,ignore=ignore);return td,dst
    def validate(self,proposal_id,timeout=300):
        p=self._find(proposal_id)
        if not p:return {"ok":False,"reason":"proposal not found"}
        td,shadow=self._copy_shadow()
        try:
            target=os.path.join(shadow,p["file"]);os.makedirs(os.path.dirname(target),exist_ok=True);shutil.copy2(os.path.join(self.root,p["candidate"]),target)
            r=subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-p","test_*.py","-v"],cwd=shadow,capture_output=True,text=True,timeout=timeout)
            val={"ok":r.returncode==0,"summary":(r.stdout+r.stderr)[-4000:]};p["validation"]=val;p["status"]="validated" if val["ok"] else "rejected_by_tests";self._save_meta();return val
        finally:shutil.rmtree(td,ignore_errors=True)
    def run_tests(self):
        r=subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-p","test_*.py","-v"],capture_output=True,text=True,cwd=self.root,timeout=300)
        return {"ok":r.returncode==0,"summary":(r.stdout+r.stderr)[-4000:]}
    def benchmark(self,proposal_id,old_time,new_time):
        p=self._find(proposal_id)
        if not p:return None
        better=float(new_time)<float(old_time);p["benchmark"]={"old":old_time,"new":new_time,"better":better}
        if not better:p["status"]="rejected_by_benchmark"
        elif p.get("validation",{}).get("ok"):p["status"]="ready_for_judge"
        self._save_meta();return p
    def install(self,proposal_id,judge_approved=False,sensitive=False,approval_gate=None):
        p=self._find(proposal_id)
        if not p:return {"installed":False,"reason":"proposal not found"}
        if p["status"] in ("rejected_by_benchmark","rejected_by_tests"):return {"installed":False,"reason":p["status"]}
        if sensitive and not judge_approved:return {"installed":False,"reason":"sensitive change requires judge + user approval"}
        if not p.get("validation",{}).get("ok"):
            val=self.validate(proposal_id)
            if not val.get("ok"):return {"installed":False,"reason":"shadow tests failed","tests":val}
        self.snapshot(p["file"]);shutil.copy2(os.path.join(self.root,p["candidate"]),self._safe_rel(p["file"]));tests=self.run_tests()
        p["status"]="installed" if tests["ok"] else "rolled_back";self._save_meta()
        if not tests["ok"]:
            self.rollback(p["file"]);return {"installed":False,"reason":"stable tests failed; rolled back","tests":tests}
        return {"installed":True,"tests":tests}
    def rollback(self,rel_path):
        prefix=rel_path.replace(os.sep,"__")+".";c=sorted(f for f in os.listdir(self.snap) if f.startswith(prefix))
        if not c:return {"rolled_back":False,"reason":"no snapshot found"}
        latest=os.path.join(self.snap,c[-1]);shutil.copy2(latest,self._safe_rel(rel_path));return {"rolled_back":True,"restored_from":c[-1]}
    def _find(self,pid):return next((p for p in self.meta["proposals"] if p["id"]==pid),None)
