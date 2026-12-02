"""Unit tests for saud.local_ai (no real Ollama: HTTP is mocked; nothing leaves this PC)."""
import json, os, re, shutil, sys, tempfile, unittest, urllib.error
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from saud import local_ai as la

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARABIC = re.compile("[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
LOG = """[cellSpurs] WorkloadAttributeSetName(attr=0x0FEFF508, "Wws_Job", "CTaskMgr")
[cellSpurs] AddWorkloadWA: pm=0x0069E400 size=11648 data=0x00000000104E9300 minC=1 maxC=5 name=Wws_Job/CTaskMgr
[sf-gputime] 1.00s: batches=60 gpu_busy=0.8 ms/s
[cellSpurs] wid=0 PM NOT LIFTED (fp=0x6FFFB30E41EE17BC size=11648) -- workload will not run
[cellSpurs] wid=0 PM dumped to X/spu_dumps/spujob_6FFFB30E41EE17BC_11648.bin
[engine] TIMEOUT run_test after 90 s
"""
GOOD = {"diagnosis": "The SPU workload Wws_Job/CTaskMgr never runs because its program is not lifted.",
        "root_cause": "PM NOT LIFTED fp=6FFFB30E41EE17BC; dump spujob_6FFFB30E41EE17BC_11648.bin",
        "recommended_action": "lift the dump and rebuild", "safe_auto_actions": ["lift_spu_dump", "format_disk"],
        "evidence_used": ["spujob_6FFFB30E41EE17BC_11648.bin"], "confidence": 0.9}


def wjson(obj, p):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f)


def make_work(d):
    os.makedirs(os.path.join(d, "logs")); os.makedirs(os.path.join(d, "spu_dumps"))
    os.makedirs(os.path.join(d, "reports", "20261202-000000"))
    lg = os.path.join(d, "logs", "run_test_a1.log")
    with open(lg, "w", encoding="utf-8") as f:
        f.write(LOG)
    with open(os.path.join(d, "spu_dumps", "spujob_6FFFB30E41EE17BC_11648.bin"), "wb") as f:
        f.write(b"\0" * 64)
    rep = {"verdict": "STOPPED_FAILED", "game": {"title": "inFamous", "title_id": "NPUA80480"},
           "stop": {"stage": "run_test", "status": "FAIL", "message": "boot test failed: did not reach graphics init",
                    "evidence": [lg], "data": {"milestones": ["elf_loaded", "window", "frames"]}}}
    wjson(rep, os.path.join(d, "reports", "20261202-000000", "report.json"))
    wjson({"items": [{"status": "RED", "item": "cellSpurs 0x73E06F91", "detail": "no handler"},
                         {"status": "GREEN", "item": "x"}]}, os.path.join(d, "reports", "link_verify_post_build.json"))


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); make_work(self.d)
        self.env = mock.patch.dict(os.environ, {"SAUD_LOCAL_AI": "1", "SAUD_OLLAMA_MODEL": ""}); self.env.start()

    def tearDown(self):
        self.env.stop(); shutil.rmtree(self.d, ignore_errors=True)


class Gating(Base):
    def test_unknown_run_test_stall_consults(self):
        self.assertTrue(la.should_consult("STOPPED_FAILED", "run_test", "FAIL", "boot test failed")[0])

    def test_pass_and_complete_never_consult(self):
        self.assertFalse(la.should_consult("COMPLETE", None, "PASS", "")[0])
        self.assertFalse(la.should_consult("STOPPED_FAILED", "run_test", "PASS", "")[0])
        self.assertFalse(la.should_consult("PAUSED_DEFERRED", "run_test", "DEFERRED", "")[0])
        self.assertFalse(la.should_consult("STOPPED_BY_USER", "run_test", "STOPPED", "")[0])

    def test_known_deterministic_stops_skip(self):
        for m in ("[engine] DISK_LOW only 3 GB free", "missing build tools: clang", "no PARAM.SFO: not a PS3 game"):
            self.assertFalse(la.should_consult("STOPPED_NEEDS_USER", "build", "NEEDS_USER", m)[0], m)

    def test_optional_layers_and_pending_fix_skip(self):
        self.assertFalse(la.should_consult("COMPLETE_BASE_ONLY", "features", "FAIL", "x")[0])
        self.assertFalse(la.should_consult("STOPPED_FAILED", "run_test", "FAIL", "x",
                                           [{"stage": "run_test", "result": "pending"}])[0])

    def test_env_toggle_off(self):
        with mock.patch.dict(os.environ, {"SAUD_LOCAL_AI": "0"}):
            self.assertFalse(la.should_consult("STOPPED_FAILED", "run_test", "FAIL", "x")[0])

    def test_offline_only_host(self):
        with self.assertRaises(ValueError):
            la._host("http://api.example.com:11434")
        self.assertEqual(la._host("localhost:11434"), "http://localhost:11434")


class Evidence(Base):
    def test_collects_real_facts_without_noise(self):
        E = la.collect_evidence(self.d)
        self.assertEqual(E["stage"], "run_test")
        self.assertEqual(E["pm_not_lifted"][0]["fp"], "6FFFB30E41EE17BC")
        self.assertEqual(E["spu_dumps"][0]["file"], "spujob_6FFFB30E41EE17BC_11648.bin")
        self.assertEqual(E["pm_not_lifted"][0]["workload"], "Wws_Job/CTaskMgr")
        self.assertEqual(E["pm_not_lifted"][0]["dump"], "spujob_6FFFB30E41EE17BC_11648.bin")
        self.assertEqual(E["red_count"], 1)
        self.assertFalse(any("sf-gputime" in l for l in E["log_tail"] + E["key_lines"]))
        p = la.build_prompt(E)
        self.assertIn("PM NOT LIFTED", p); self.assertIn("spujob_6FFFB30E41EE17BC_11648.bin", p)
        self.assertIn("workload Wws_Job/CTaskMgr", p); self.assertIn("cellSpurs 0x73E06F91", p); self.assertIsNone(ARABIC.search(p))

    def test_model_order_hermes_first(self):
        inst = ["nomic-embed-text:latest", "qwen2.5-coder:7b", "qwen3:14b", "hermes3:8b", "qwen2.5-coder:1.5b-base"]
        self.assertEqual(la.candidates(inst)[:3], ["hermes3:8b", "qwen3:14b", "qwen2.5-coder:7b"])
        self.assertEqual(la.candidates(inst, preferred="qwen2.5-coder:7b")[0], "qwen2.5-coder:7b")
        self.assertEqual(la.candidates(["qwen3:14b", "llama3.1:8b"])[0], "qwen3:14b")      # no Hermes installed
        self.assertNotIn("nomic-embed-text:latest", la.candidates(inst))

    def test_parse_json_tolerates_think_and_fences(self):
        self.assertEqual(la.parse_json('<think>x</think>```json\n{"a": 1}\n```'), {"a": 1})


class FakeResp:
    def __init__(self, obj): self.b = json.dumps(obj).encode()
    def read(self): return self.b
    def __enter__(self): return self
    def __exit__(self, *a): return False


class Ollama(Base):
    def fake(self, chat_content, models=("qwen3:14b",)):
        calls = []
        def urlopen(req, timeout=None):
            calls.append((req.full_url, timeout))
            if req.full_url.endswith("/api/tags"):
                return FakeResp({"models": [{"name": m} for m in models]})
            body = json.loads(req.data)
            calls.append(body["model"])
            c = chat_content(body["model"]) if callable(chat_content) else chat_content
            return FakeResp({"message": {"content": c}})
        return urlopen, calls

    def test_mocked_diagnosis_saved_and_grounded(self):
        f, calls = self.fake(json.dumps(GOOD))
        with mock.patch("urllib.request.urlopen", f):
            D = la.diagnose(self.d, log=lambda m: None)
        self.assertEqual(D["status"], "ok"); self.assertEqual(D["model"], "qwen3:14b")
        self.assertEqual(D["safe_auto_actions"], ["lift_spu_dump"]); self.assertEqual(D["rejected_actions"], ["format_disk"])
        self.assertTrue(D["grounded"]); self.assertIn("6FFFB30E41EE17BC", D["grounded_on"])
        self.assertFalse(D["applied_automatically"])
        with open(os.path.join(self.d, "reports", "local_ai_diagnosis.json"), encoding="utf-8") as f:
            saved = json.load(f)
        self.assertEqual(saved["model"], "qwen3:14b")
        self.assertTrue(all(u.startswith("http://127.0.0.1:11434") for u, _ in [c for c in calls if isinstance(c, tuple)]))

    def test_offline_never_raises(self):
        def down(req, timeout=None):
            raise urllib.error.URLError("connection refused")
        msgs = []
        with mock.patch("urllib.request.urlopen", down):
            D = la.diagnose(self.d, log=msgs.append)
        self.assertEqual(D["status"], "offline"); self.assertTrue(any("offline" in m for m in msgs))
        self.assertTrue(os.path.isfile(os.path.join(self.d, "reports", "local_ai_diagnosis.json")))

    def test_hermes_fails_then_fallback_model(self):
        def content(model):
            if "hermes" in model:
                raise TimeoutError("timed out")
            return json.dumps(GOOD)
        f, calls = self.fake(content, models=("hermes3:8b", "qwen3:14b"))
        with mock.patch("urllib.request.urlopen", f):
            D = la.diagnose(self.d, log=lambda m: None)
        self.assertEqual([m["model"] for m in D["models_tried"]], ["hermes3:8b", "qwen3:14b"])
        self.assertFalse(D["models_tried"][0]["ok"]); self.assertEqual(D["model"], "qwen3:14b")

    def test_junk_answer_is_error_not_crash(self):
        f, _ = self.fake("not json at all")
        with mock.patch("urllib.request.urlopen", f):
            D = la.diagnose(self.d, log=lambda m: None)
        self.assertEqual(D["status"], "error")


class EngineHook(unittest.TestCase):
    def test_engine_gates_before_calling_ai(self):
        from saud import autoconv
        eng = autoconv.Engine.__new__(autoconv.Engine)
        eng.local_ai_on, eng.local_ai, eng.tried, eng.notes, eng.wdir = True, None, [], [], tempfile.gettempdir()
        eng.log = lambda m: None
        eng.stop_at = ("run_test", autoconv.Result("PASS", "ok"))
        with mock.patch.object(la, "diagnose") as d:
            eng._local_ai_fallback("COMPLETE")
            d.assert_not_called()
            eng.local_ai_on = False
            eng.stop_at = ("run_test", autoconv.Result("FAIL", "boot test failed"))
            eng._local_ai_fallback("STOPPED_FAILED")
            d.assert_not_called()


class NoArabic(unittest.TestCase):
    def test_zero_arabic_characters(self):
        for p in ("saud/local_ai.py", "tests/test_local_ai.py"):
            with open(os.path.join(ROOT, p), encoding="utf-8") as f:
                txt = f.read()
            self.assertIsNone(ARABIC.search(txt), p)


if __name__ == "__main__":
    unittest.main()
