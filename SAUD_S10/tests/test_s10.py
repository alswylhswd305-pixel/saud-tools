import json, os, shutil, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

def make_root():
    root = tempfile.mkdtemp(prefix="s10_test_")
    for d in ["core", "agents", "tools", "memory", "research", "search_engine", "ai_eyes",
              "skills", "sandbox", "workspaces", "benchmarks", "logs", "backups", "config", "installer", "tests", "voice"]:
        os.makedirs(os.path.join(root, d), exist_ok=True)
    src_cfg = os.path.join(ROOT, "config", "s10_config.json")
    with open(src_cfg, encoding="utf-8") as f:
        cfg = json.load(f)
    cfg["workspace"] = "workspaces/default"
    with open(os.path.join(root, "config", "s10_config.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f)
    return root

class TestPermissions(unittest.TestCase):
    def test_levels(self):
        from core.permissions import PermissionManager, PermissionDenied
        pm = PermissionManager(2)
        self.assertTrue(pm.require(2))
        with self.assertRaises(PermissionDenied):
            pm.require(3)

    def test_level4_requires_approval(self):
        from core.permissions import PermissionManager, ApprovalRequired
        pm = PermissionManager(5)
        with self.assertRaises(ApprovalRequired):
            pm.require(4, "install something")

class TestGuards(unittest.TestCase):
    def test_security_guard_blocks(self):
        from core.guards import SecurityGuard
        ok, msg = SecurityGuard().check({"type": "run_python", "code": "import os; os.remove('x')"})
        self.assertFalse(ok)

    def test_code_guard_syntax(self):
        from core.guards import CodeGuard
        ok, _ = CodeGuard().check({"type": "run_python", "code": "def f(:"})
        self.assertFalse(ok)

    def test_judge_rejects_on_red(self):
        from core.guards import Judge
        d = Judge().decide([{"confidence": "low", "risk": "high", "verdict": "BLOCKED", "reason": "x"}], [])
        self.assertEqual(d["decision"], "REJECT")

class TestMemory(unittest.TestCase):
    def test_vault_sections_and_secrets(self):
        from memory.vault import MemoryVault
        from core.guards import MemoryGuard
        root = make_root()
        v = MemoryVault(root, MemoryGuard())
        r = v.add("project_memory", "WO3U project uses JSON patches", source="user", project="wo3u")
        self.assertTrue(r["stored"])
        bad = v.add("glossary", "the password is hunter2")
        self.assertFalse(bad["stored"])
        hits = v.search("project_memory", "WO3U")
        self.assertEqual(len(hits), 1)
        shutil.rmtree(root)

class TestFileTools(unittest.TestCase):
    def test_write_backup_and_escape_block(self):
        from tools.file_tools import safe_write, safe_read, WorkspaceError
        root = make_root()
        ws = os.path.join(root, "workspaces", "default")
        safe_write(root, "workspaces/default/a.txt", "v1", os.path.join(root, "backups", "auto"))
        safe_write(root, "workspaces/default/a.txt", "v2", os.path.join(root, "backups", "auto"))
        self.assertEqual(safe_read(root, "workspaces/default/a.txt"), "v2")
        self.assertEqual(len(os.listdir(os.path.join(root, "backups", "auto"))), 1)
        with self.assertRaises(WorkspaceError):
            safe_read(root, "../outside.txt")
        shutil.rmtree(root)

class TestPool(unittest.TestCase):
    def test_governor_and_pool(self):
        from agents.pool import AgentPool, ResourceGovernor
        from agents.council import DynamicCouncil
        council = DynamicCouncil.for_intent("code")
        pool = AgentPool(council, ResourceGovernor(4), user_away=False)
        self.assertGreaterEqual(pool.active_limit, 1)
        m = pool.activate_next()
        self.assertIsNotNone(m)
        pool.done(m)
        self.assertEqual(m.status, "Done")

class TestOrchestrator(unittest.TestCase):
    def _core(self, level=2):
        from core.orchestrator import S10Core
        root = make_root()
        core = S10Core(root, {"permissions_level": level})
        return root, core

    def test_write_file_task(self):
        root, core = self._core()
        res = core.run("write hello.txt with content السلام عليكم")
        self.assertIn(res["status"], ("green", "yellow"))
        with open(os.path.join(root, "workspaces", "default", "hello.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "السلام عليكم")
        shutil.rmtree(root)

    def test_python_task_runs_in_sandbox(self):
        root, core = self._core()
        res = core.run("run python print(2+2)")
        step = res["steps"][0]
        self.assertEqual(step.get("stdout", "").strip(), "4")
        shutil.rmtree(root)

    def test_dangerous_code_blocked(self):
        root, core = self._core()
        res = core.run("run python import os; os.remove('x')")
        self.assertEqual(res["status"], "red")
        shutil.rmtree(root)

    def test_permission_denied_low_level(self):
        root, core = self._core(level=0)
        res = core.run("write a.txt with content x")
        self.assertEqual(res["status"], "red")
        self.assertIn("PERMISSION", res["verdict"])
        shutil.rmtree(root)

    def test_trace_written(self):
        root, core = self._core()
        core.run("write t.txt with content 1")
        with open(os.path.join(root, "logs", "trace.jsonl"), encoding="utf-8") as f:
            lines = f.readlines()
        self.assertGreater(len(lines), 2)
        shutil.rmtree(root)

class TestResearchLab(unittest.TestCase):
    def test_checkpoint_resume_and_brief(self):
        from research.lab import DeepResearchLab
        root = make_root()
        fake_results = iter([
            {"results": [{"title": "A", "url": "https://docs.example.com/a", "reliability": "high"},
                          {"title": "B", "url": "https://example.com/b", "reliability": "medium"}]},
            {"results": []},
            {"results": []},
        ])
        lab = DeepResearchLab(root, search_fn=lambda q: next(fake_results), budget=3)
        s = lab.run("best way to translate a game")
        self.assertTrue(s["done"])
        brief = lab.morning_brief(s["query"] and os.listdir(os.path.join(root, "research", "checkpoints"))[0].replace(".json", ""))
        self.assertGreaterEqual(brief["discoveries"], 2)
        self.assertTrue(s["dead_ends"])
        shutil.rmtree(root)

class TestSkillForge(unittest.TestCase):
    def test_pattern_to_skill(self):
        from skills.forge import SkillForge
        root = make_root()
        f = SkillForge(root, threshold=3)
        for _ in range(2):
            self.assertFalse(f.observe("coding", True, "task")["proposed"])
        r = f.observe("coding", True, "task")
        self.assertTrue(r["proposed"])
        inst = f.approve("coding", test_fn=lambda: True)
        self.assertTrue(inst["installed"])
        shutil.rmtree(root)

class TestSelfImprovement(unittest.TestCase):
    def test_propose_reject_and_rollback(self):
        from self_improve import SelfImprovement
        root = make_root()
        mod = os.path.join(root, "core", "sample.py")
        with open(mod, "w") as f:
            f.write("VALUE = 1\n")
        si = SelfImprovement(root)
        prop = si.propose("core/sample.py", "VALUE = 2\n", "test patch")
        # benchmark regression -> rejected
        si.benchmark(prop["id"], old_time=1.0, new_time=2.0)
        inst = si.install(prop["id"])
        self.assertFalse(inst["installed"])
        with open(mod) as f:
            self.assertEqual(f.read(), "VALUE = 1\n")
        # snapshot + manual rollback works
        si.snapshot("core/sample.py")
        with open(mod, "w") as f:
            f.write("VALUE = 99\n")
        rb = si.rollback("core/sample.py")
        self.assertTrue(rb["rolled_back"])
        with open(mod) as f:
            self.assertNotIn("99", f.read())
        shutil.rmtree(root)

class TestRegistry(unittest.TestCase):
    def test_registry_defaults_and_history(self):
        from tools.registry import ToolRegistry
        root = make_root()
        r = ToolRegistry(root)
        self.assertIn("filesystem", r.tools)
        r.record_use("python", ok=False)
        self.assertEqual(r.tools["python"].failures, 1)
        shutil.rmtree(root)

if __name__ == "__main__":
    unittest.main(verbosity=2)
