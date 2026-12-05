"""saud.fixlib -- fix library: kill switches, built-in fixes, detectors (2026-12-04). Temporary DB only."""
import os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from saud import fixlib                                   # noqa: E402
from saud.fixmemory import FixMemory, seed                # noqa: E402

LOG = """[saud-hle] SJISstoUTF8s -> 0
[saud-jq] job #0 0x19C48C00 (queue 0x19C7D100 port 0x19C7E180): binary 0x00512345 size 4096 fp=0x65C7689EF577C37D desc 64 B
[saud-ovl] registered SPU overlay program 0xB8875829232207BA (main + 2 overlays)
"""


class KillSwitch(unittest.TestCase):
    def test_parse(self):
        self.assertTrue(fixlib.killed("a", {"SAUD_FIX_OFF": "x, a ;b"}))
        self.assertTrue(fixlib.killed("zzz", {"SAUD_FIX_OFF": "all"}))
        self.assertFalse(fixlib.killed("a", {"SAUD_FIX_OFF": ""}))
        self.assertFalse(fixlib.killed("a", {}))

    def test_builtin_maps_to_its_runtime_switch(self):
        es = [dict(id="builtin-spurs-job-queue", action={"type": "builtin", "kill_switch": "SAUD_JQ_OFF=1"}),
              dict(id="run-dev-flash-needed", action={"type": "set_env_dev_flash"})]
        self.assertEqual(fixlib.env_for_killed(es, {"SAUD_FIX_OFF": "builtin-spurs-job-queue,run-dev-flash-needed"}),
                         {"SAUD_JQ_OFF": "1"})
        self.assertEqual(fixlib.env_for_killed(es, {}), {})


class Library(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.mem = FixMemory(os.path.join(self.d.name, "m.sqlite"))
        seed(self.mem)

    def tearDown(self):
        self.mem.close(); self.d.cleanup()

    def test_every_runtime_fix_is_seeded_with_detector_and_switch_field(self):
        ids = {e["id"] for e in self.mem.entries()}
        for e in fixlib.RUNTIME_FIXES:
            self.assertIn(e["id"], ids)
            self.assertEqual(e["action"]["type"], "builtin")
            self.assertIn("kill_switch", e["action"])

    @unittest.skipUnless(os.path.exists(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "runtime_layer", "src", "saud_spu_channels.c")),
                         "needs the engine runtime sources, which are not published in this repo")
    def test_check_finds_real_switches(self):
        rows, problems = fixlib.check(self.mem)
        by = {r["id"]: r for r in rows}
        self.assertEqual(by["builtin-spurs-job-queue"]["kill_switch"], "SAUD_JQ_OFF=1")
        self.assertEqual(by["build-heap-exhausted"]["kill_switch"], "SAUD_FIX_OFF=build-heap-exhausted")
        # every entry has a kill switch that exists in its code (the SPU finder rule got SAUD_SPU_DATAWORD_RULE_OFF, 21:3x)
        self.assertEqual([p for p in problems if "kill switch" in p], [])
        self.assertEqual(by["builtin-spu-finder-datawords"]["kill_switch"], "SAUD_SPU_DATAWORD_RULE_OFF=1")

    def test_builtin_not_offered_as_a_failure_fix(self):
        ids = {e["id"] for e, _, _ in self.mem.match_text(LOG, "run_test")}
        self.assertNotIn("builtin-spurs-job-queue", ids)
        ids2 = {e["id"] for e, _, _ in self.mem.match_text(LOG, "run_test", include_builtin=True)}
        self.assertIn("builtin-spurs-job-queue", ids2)

    def test_record_active_per_game(self):
        used = fixlib.record_active(self.mem, LOG, "TEST00001", "run1", "play_test")
        self.assertEqual(sorted(used), ["builtin-hle-missing-functions", "builtin-spu-overlay-registration",
                                        "builtin-spurs-job-queue", "builtin-spurs-raw-jobs"])
        self.assertEqual(self.mem.get("builtin-spurs-job-queue")["status"], "proven")
        self.assertEqual(fixlib.record_active(self.mem, LOG, "TEST00001", "run1", "play_test"), [])   # once per run


if __name__ == "__main__":
    unittest.main()
