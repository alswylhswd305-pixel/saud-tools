import json, os, tempfile, unittest
import load_trace_doctor as L

SYN = """=== ps3recomp game runner ===
[SYS] sys_ppu_thread_create tid=2 name="TIER::LoadThread()" entry=0x0 arg=0x0
[sf-gputime] on: GPU timestamp per batch
[sf-gputime] 1.00s: batches=60 gpu_busy=1
[fs] open '/dev_bdvd/a.psarc' -> fd 3
[fs] read fd=3 nbytes=32 -> 32 (magic=1)
[sf-gputime] 1.00s: batches=60 gpu_busy=1
[ab] press 0x4000 at 3 s
[spu-smc] NEW site #0 img=42 entry=0x00A2C stop pc=0x00A68 word 0x0 (steps=1) -- handing to the interpreter
[spu-smc] total hand-offs 1 (distinct sites so far: 1)
[spu-smc] total hand-offs 2 (distinct sites so far: 1)
[sys_memory] mmapper_allocate_memory size=0x100000 -> 0x59000000
[fs] stat '/dev_hdd0/x.dat' -> ENOENT
[sf-gputime] 1.00s: batches=10 gpu_busy=1
[null-read] guest read32 from 0x00000011 (NULL+0x11) by guest-fn=0x00560238
[null-call] guest called a NULL function pointer (near lr=0x00560290, tid=1)
[sysPrxForUser] sys_process_exit(code=1)
"""


def write(d, name, text):
    p = os.path.join(d, name)
    open(p, "w").write(text)
    return p


class T(unittest.TestCase):
    def test_parse(self):
        with tempfile.TemporaryDirectory() as d:
            log = write(d, "a.log", SYN)
            res = write(d, "r.json", json.dumps({"elapsed_s": 6.0}))
            s, bins, out = L.cmd_parse(L.argparse.Namespace(log=log, result=res, out=os.path.join(d, "o"), label="syn"))
            self.assertEqual(s["load"]["opens"], 1)
            self.assertEqual(s["load"]["stat_enoent"], 1)
            self.assertEqual(s["spu"]["interp_handoffs_logged_max"], 2)
            self.assertEqual(s["spu"]["interp_distinct_sites"], 1)
            self.assertEqual(s["first_fault"]["kind"], "null_read")
            self.assertEqual(s["memory"]["sys_alloc_bytes"], 0x100000)
            self.assertTrue(all(e["t"] <= 6.0 for e in s["last_10s"]))
            self.assertIn("red", [b["status"] for b in bins])
            for f in ("report.html", "timeline.png", "events.csv", "summary.json", "timeline_bins.csv"):
                self.assertTrue(os.path.isfile(os.path.join(out, f)), f)

    def test_unknown_not_zero(self):
        with tempfile.TemporaryDirectory() as d:
            log = write(d, "a.log", "[fs] open '/x' -> fd 3\n")
            s, bins, _ = L.cmd_parse(L.argparse.Namespace(log=log, result=None, out=os.path.join(d, "o"), label="x"))
            self.assertIsNone(s["spu"]["interp_handoffs_logged_max"])
            self.assertIsNone(s["draws"]["d3d_draw_counter_last"])

    def test_ab_rejects_two_variables(self):
        with tempfile.TemporaryDirectory() as d:
            for n in ("A1", "B1", "A2"):
                write(d, n + ".log", SYN)
            man = {"synthetic": True, "baseline": "A1", "sequence": ["A1", "B1", "A2"], "trials": [
                {"name": "A1", "log": "A1.log", "settings": {"x": 0, "y": 0}},
                {"name": "B1", "log": "B1.log", "settings": {"x": 1, "y": 1}},
                {"name": "A2", "log": "A2.log", "settings": {"x": 0, "y": 0}}]}
            mp = write(d, "m.json", json.dumps(man))
            L.cmd_ab(L.argparse.Namespace(manifest=mp, out=os.path.join(d, "ab")))
            rep = json.load(open(os.path.join(d, "ab", "ab_report.json")))
            self.assertTrue(rep["problems"])
            self.assertTrue(rep["conclusion"].startswith("Inconclusive"))


if __name__ == "__main__":
    unittest.main()
