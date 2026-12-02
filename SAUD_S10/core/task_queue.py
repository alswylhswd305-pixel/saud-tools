"""Persistent local task queue used by AI Eyes background worker."""
from __future__ import annotations
import json, os, threading, time, uuid


class TaskQueue:
    def __init__(self, root):
        self.path = os.path.join(root, "tasks", "queue.json")
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.lock = threading.RLock()
        if not os.path.exists(self.path):
            self._save({"tasks": []})

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {"tasks": []}

    def _save(self, obj):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    def add(self, task, project="default", mode="normal"):
        with self.lock:
            d = self._load()
            item = {"id": uuid.uuid4().hex[:10], "task": task, "project": project,
                    "mode": mode, "status": "queued", "created_at": time.time(),
                    "started_at": None, "finished_at": None, "result": None}
            d["tasks"].append(item)
            self._save(d)
            return item

    def claim_next(self):
        with self.lock:
            d = self._load()
            for t in d["tasks"]:
                if t["status"] == "queued":
                    t["status"] = "running"; t["started_at"] = time.time()
                    self._save(d)
                    return dict(t)
            return None

    def finish(self, task_id, result, status="done"):
        with self.lock:
            d = self._load()
            for t in d["tasks"]:
                if t["id"] == task_id:
                    t["status"] = status; t["finished_at"] = time.time(); t["result"] = result
                    break
            self._save(d)

    def list(self, limit=30):
        with self.lock:
            return self._load().get("tasks", [])[-limit:]

    def clear_finished(self):
        with self.lock:
            d = self._load(); d["tasks"] = [t for t in d["tasks"] if t["status"] in ("queued", "running")]
            self._save(d)
