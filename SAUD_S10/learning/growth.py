"""Adaptive Growth Engine: learns *workflows and skill priorities* from usage.
It does not claim to retrain model weights automatically.
"""
from __future__ import annotations
import json, os, time


class GrowthEngine:
    def __init__(self, root):
        self.path = os.path.join(root, "learning", "growth.json")
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.data = self._load()

    def _load(self):
        if os.path.exists(self.path):
            try:
                with open(self.path, encoding="utf-8") as f: return json.load(f)
            except Exception: pass
        return {"domains": {}, "recommendations": []}

    def _save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(self.data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    def record(self, domain, success, latency_s=None, error=""):
        d = self.data["domains"].setdefault(domain, {"uses": 0, "successes": 0, "failures": 0,
                                                        "avg_latency_s": None, "last_used": None})
        d["uses"] += 1; d["successes" if success else "failures"] += 1; d["last_used"] = time.time()
        if latency_s is not None:
            old = d["avg_latency_s"]
            d["avg_latency_s"] = round(latency_s if old is None else old * 0.8 + latency_s * 0.2, 3)
        if not success and error:
            rec = {"domain": domain, "reason": error[:240], "ts": time.time(), "status": "candidate"}
            self.data["recommendations"].append(rec)
            self.data["recommendations"] = self.data["recommendations"][-100:]
        self._save(); return d

    def profile(self):
        out = {}
        for k, v in self.data["domains"].items():
            uses = max(v["uses"], 1)
            out[k] = {**v, "success_rate": round(v["successes"] / uses, 3)}
        return out

    def priority_domains(self, limit=5):
        p = self.profile()
        return sorted(p.items(), key=lambda kv: (kv[1]["uses"], -kv[1]["success_rate"]), reverse=True)[:limit]
