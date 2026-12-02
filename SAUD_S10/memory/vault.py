"""Memory Vault — organized, sourced, dated memory. Nothing blind."""
import json, os, time

SECTIONS = ["project_memory", "style_memory", "successful_solutions", "failure_memory",
            "gray_memory", "glossary", "model_scores", "skill_history", "tool_history", "research_memory"]

class MemoryVault:
    def __init__(self, root, memory_guard=None):
        self.root = os.path.join(root, "memory")
        self.guard = memory_guard
        os.makedirs(self.root, exist_ok=True)
        self.data = {s: self._load(s) for s in SECTIONS}

    def _path(self, section):
        return os.path.join(self.root, f"{section}.json")

    def _load(self, section):
        p = self._path(section)
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        return []

    def add(self, section, text, source="user", project="default", confidence="medium"):
        assert section in SECTIONS, section
        if self.guard:
            ok, msg = self.guard.check(text)
            if not ok:
                return {"stored": False, "reason": msg}
        rec = {"text": text, "source": source, "project": project,
               "date": time.strftime("%Y-%m-%d %H:%M:%S"), "confidence": confidence}
        self.data[section].append(rec)
        self._save(section)
        return {"stored": True, "record": rec}

    def _save(self, section):
        p = self._path(section)
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data[section], f, ensure_ascii=False, indent=1)
        os.replace(tmp, p)

    def search(self, section, keyword):
        return [r for r in self.data.get(section, []) if keyword.lower() in r["text"].lower()]

    def recent_failures(self, project=None, limit=10):
        rows = self.data["failure_memory"]
        if project:
            rows = [r for r in rows if r.get("project") == project]
        return rows[-limit:]
