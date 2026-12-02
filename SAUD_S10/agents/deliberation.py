"""Council deliberation using one local model sequentially.
This gives role separation without loading dozens of full models into VRAM.
Only concise visible rationales are stored; no hidden chain-of-thought is requested.
"""
from __future__ import annotations
import json, os, time, uuid


class CouncilDeliberator:
    def __init__(self, root, adapter, trace=None):
        self.root, self.adapter, self.trace = root, adapter, trace
        self.dir = os.path.join(root, "logs", "council")
        os.makedirs(self.dir, exist_ok=True)

    def deliberate(self, task, roles, max_roles=6):
        run_id = uuid.uuid4().hex[:8]
        messages = []
        shared = ""
        for role in list(roles)[:max_roles]:
            if not getattr(self.adapter, "available", False):
                break
            prompt = (
                f"You are the {role} in S10 Majlis. Task: {task}\n"
                f"Previous council notes:\n{shared[-4000:]}\n\n"
                "Return a concise PUBLIC work note only, no hidden reasoning. Use exactly these labels:\n"
                "PROPOSAL: ...\nEVIDENCE_NEEDED: ...\nRISK: low|medium|high\nNEXT: ..."
            )
            try:
                text = self.adapter.chat([{"role":"system","content":"Be concise, factual, and tool-aware."},
                                          {"role":"user","content":prompt}], max_tokens=400)
                item = {"role": role, "text": text, "ts": time.time()}
                messages.append(item); shared += f"\n[{role}] {text}"
                if self.trace: self.trace.emit(role, "COUNCIL NOTE", "role review", text[:180], "green")
            except Exception as e:
                messages.append({"role": role, "error": str(e), "ts": time.time()})
                if self.trace: self.trace.emit(role, "COUNCIL ERROR", "model call failed", str(e)[:180], "yellow")
        p = os.path.join(self.dir, f"{run_id}.json")
        with open(p, "w", encoding="utf-8") as f: json.dump({"task":task,"messages":messages}, f, ensure_ascii=False, indent=2)
        return {"run_id": run_id, "messages": messages}
