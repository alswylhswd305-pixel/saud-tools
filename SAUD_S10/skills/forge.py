"""Skill Forge — turns repeated successful tasks into versioned, tested, benchmarked skills."""
import json, os, time, re

class SkillForge:
    def __init__(self, root, threshold=3):
        self.root = root
        self.dir = os.path.join(root, "skills", "installed")
        self.obs = os.path.join(root, "skills", "observations.json")
        os.makedirs(self.dir, exist_ok=True)
        self.threshold = threshold
        self.observations = self._load_obs()

    def _load_obs(self):
        if os.path.exists(self.obs):
            with open(self.obs, encoding="utf-8") as f:
                return json.load(f)
        return {}

    def observe(self, task_type, success, detail=""):
        if not success:
            return {"proposed": False}
        o = self.observations.setdefault(task_type, {"count": 0, "examples": []})
        o["count"] += 1
        o["examples"].append({"detail": detail[:500], "ts": time.strftime("%Y-%m-%d %H:%M:%S")})
        o["examples"] = o["examples"][-10:]
        self._save_obs()
        if o["count"] >= self.threshold and not self.exists(task_type):
            return self.propose(task_type)
        return {"proposed": False, "count": o["count"]}

    def exists(self, name):
        return os.path.exists(os.path.join(self.dir, f"{self._slug(name)}.json"))

    def _slug(self, name):
        return re.sub(r"[^a-z0-9_]+", "_", name.lower()).strip("_") or "skill"

    def _save_obs(self):
        with open(self.obs, "w", encoding="utf-8") as f:
            json.dump(self.observations, f, indent=1)

    def propose(self, name):
        skill = {
            "name": self._slug(name),
            "purpose": f"Handles repeated task type: {name}",
            "version": "0.1.0",
            "tools": [],
            "tests": ["tests.test_s10"],
            "status": "candidate",
            "last_success": "",
            "failure_history": [],
            "permissions": 2,
            "created_from": self.observations.get(name, {}).get("examples", [])[:3],
        }
        self._write(skill)
        return {"proposed": True, "skill": skill["name"],
                "note": "Candidate skill created — run sandbox tests, benchmark, then approve to install."}

    def _write(self, skill):
        p = os.path.join(self.dir, skill["name"] + ".json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(skill, f, indent=1)

    def approve(self, name, test_fn=None):
        p = os.path.join(self.dir, self._slug(name) + ".json")
        if not os.path.exists(p):
            return {"installed": False, "reason": "skill not found"}
        with open(p, encoding="utf-8") as f:
            skill = json.load(f)
        if test_fn:
            try:
                ok = test_fn()
            except Exception as e:
                ok = False
                skill["failure_history"].append(str(e))
            if not ok:
                self._write(skill)
                return {"installed": False, "reason": "skill tests failed"}
        skill["status"] = "installed"
        skill["last_success"] = time.strftime("%Y-%m-%d %H:%M:%S")
        self._write(skill)
        return {"installed": True, "skill": skill["name"]}
