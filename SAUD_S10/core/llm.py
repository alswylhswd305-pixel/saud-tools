"""Model Adapter Layer for LM Studio's OpenAI-compatible local API."""
from __future__ import annotations
import json, time, urllib.request

class LMStudioAdapter:
    def __init__(self, base_url="http://localhost:1234/v1", model="auto", timeout=60):
        self.base_url=base_url.rstrip("/"); self.requested_model=model or "auto"; self.timeout=timeout
        self.models=[]; self.model=None; self.available=False; self.last_latency_s=None
        self.refresh()

    @property
    def name(self): return self.model or "lm-studio"

    def refresh(self):
        try:
            req=urllib.request.Request(self.base_url+"/models",method="GET")
            with urllib.request.urlopen(req,timeout=3) as r: data=json.loads(r.read().decode())
            self.models=[x.get("id") for x in data.get("data",[]) if x.get("id")]
            self.model=self._choose(self.requested_model); self.available=bool(self.model)
        except Exception:
            self.models=[]; self.model=None; self.available=False
        return self.available

    def _choose(self, requested):
        if not self.models: return None
        if requested and requested not in ("auto","qwen"):
            if requested in self.models: return requested
            low=requested.lower()
            for m in self.models:
                if low in m.lower(): return m
        if requested=="qwen":
            for m in self.models:
                if "qwen" in m.lower(): return m
        return self.models[0]

    def chat(self,messages,temperature=0.25,max_tokens=1200):
        if not self.available and not self.refresh(): raise RuntimeError("LM Studio server/model unavailable")
        payload=json.dumps({"model":self.model,"messages":messages,"temperature":temperature,"max_tokens":max_tokens}).encode()
        req=urllib.request.Request(self.base_url+"/chat/completions",data=payload,headers={"Content-Type":"application/json"},method="POST")
        t=time.time()
        with urllib.request.urlopen(req,timeout=self.timeout) as r: data=json.loads(r.read().decode())
        self.last_latency_s=round(time.time()-t,3)
        return data["choices"][0]["message"]["content"]

    def chat_json(self,messages,temperature=0.1,max_tokens=1000):
        text=self.chat(messages,temperature,max_tokens).strip()
        if text.startswith("```"):
            lines=text.splitlines(); text="\n".join(lines[1:-1]) if len(lines)>2 else text
            if text.lstrip().startswith("json"): text=text.lstrip()[4:].lstrip()
        a=text.find("{"); b=text.rfind("}")
        if a>=0 and b>a: text=text[a:b+1]
        return json.loads(text)

class UnavailableAdapter:
    name="no-local-model"; available=False; model=None; models=[]; last_latency_s=None
    def refresh(self): return False
    def chat(self,*a,**k): raise RuntimeError("LM Studio is not running or no model is loaded")
    def chat_json(self,*a,**k): raise RuntimeError("LM Studio is not running or no model is loaded")

def get_adapter(config):
    lm=LMStudioAdapter(**config.get("lm_studio",{}))
    return lm if lm.available else UnavailableAdapter()
