"""Tests for the SPURS autolift (2026-12-02): run-time policy-module dumps lifted at LS 0xA00, the fix rule that
triggers it from a run log, and the generic LFQueue HLE (PushBody 0x8A85674D, DetachLv2EventQueue 0x73E06F91)."""
import hashlib
import os
import re
import struct
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from saud import spu_jobs
from saud import fixmemory

PM_LINE = "[cellSpurs] wid=0 PM NOT LIFTED (fp=0x6FFFB30E41EE17BC size=11648) -- workload will not run\n"
GENERIC = os.path.join(ROOT, "hle_pack", "generic")
NID_SUFFIX = bytes.fromhex("6759659904250490566427499489741A")


def nid(name):
    return struct.unpack("<I", hashlib.sha1(name.encode() + NID_SUFFIX).digest()[:4])[0]


def arabic(text):
    return [c for c in text if 0x0600 <= ord(c) <= 0x06FF or 0x0750 <= ord(c) <= 0x077F or 0xFB50 <= ord(c) <= 0xFEFF]


class PmFingerprints(unittest.TestCase):
    def test_reads_pm_lines_from_logs(self):
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "run_test_a1.log"), "w").write("noise\n" + PM_LINE)
            open(os.path.join(d, "explore_a2.log"), "w").write(PM_LINE.replace("6FFFB30E41EE17BC", "00000000deadbeef"))
            open(os.path.join(d, "other.bin"), "w").write(PM_LINE.replace("6FFF", "AAAA"))
            self.assertEqual(spu_jobs.pm_fingerprints(d), {"6FFFB30E41EE17BC", "00000000DEADBEEF"})

    def test_missing_dir_is_empty(self):
        self.assertEqual(spu_jobs.pm_fingerprints(os.path.join(tempfile.gettempdir(), "no_such_saud_dir_xyz")), set())

    def test_dump_fingerprint_from_name_and_content(self):
        with tempfile.TemporaryDirectory() as d:
            raw = b"\x40\x80\x00\x03" * 8
            p = os.path.join(d, "spujob_6fffb30e41ee17bc_32.bin"); open(p, "wb").write(raw)
            self.assertEqual(spu_jobs.dump_fingerprint(p), "6FFFB30E41EE17BC")
            q = os.path.join(d, "anything.bin"); open(q, "wb").write(raw)
            self.assertEqual(spu_jobs.dump_fingerprint(q), f"{spu_jobs.fnv1a64(raw):016X}")

    def test_pm_base_is_spurs_policy_load_base(self):
        self.assertEqual(spu_jobs.PM_BASE, 0xA00)


class LiftPolicyModule(unittest.TestCase):
    def setUp(self):
        if not os.path.isfile(os.path.join(spu_jobs.TOOLS, "spu_lifter.py")):
            self.skipTest("ps3recomp tools not found")

    def _blob(self):
        # il $3,1 ; bi $0  (return) -- a minimal SPU function
        return bytes.fromhex("40800083") + bytes.fromhex("35000000") + b"\x00" * 8

    def test_pm_lifted_at_0xA00_and_registered(self):
        raw = self._blob()
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, f"spujob_{spu_jobs.fnv1a64(raw):016X}_{len(raw)}.bin"); open(p, "wb").write(raw)
            r = spu_jobs.lift_raw_job(p, os.path.join(d, "out"), log=lambda *_: None, base=spu_jobs.PM_BASE)
            self.assertTrue(r["ok"], r)
            self.assertEqual(r["base"], 0xA00)
            self.assertTrue(r["name"].startswith("pm_"))
            reg = open(os.path.join(d, "out", r["name"] + "_register", "spu_recomp.c"), encoding="ascii").read()
            self.assertIn(f"{r['name']}_spu_func_00000A00", reg)
            self.assertIn(f"spu_workload_register_img(0x{r['fp']}ULL", reg)
            self.assertIn("policy module", reg)

    def test_job_still_lifted_at_0(self):
        raw = self._blob()
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, f"spujob_{spu_jobs.fnv1a64(raw):016X}_{len(raw)}.bin"); open(p, "wb").write(raw)
            r = spu_jobs.lift_raw_job(p, os.path.join(d, "out"), log=lambda *_: None)
            self.assertTrue(r["ok"], r)
            self.assertEqual(r["base"], 0)
            self.assertTrue(r["name"].startswith("job_"))
            reg = open(os.path.join(d, "out", r["name"] + "_register", "spu_recomp.c"), encoding="ascii").read()
            self.assertIn(f"{r['name']}_spu_func_00000000", reg)

    def test_wrong_name_fingerprint_refused(self):
        raw = self._blob()
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "spujob_0000000000000001_16.bin"); open(p, "wb").write(raw)
            r = spu_jobs.lift_raw_job(p, os.path.join(d, "out"), log=lambda *_: None, base=spu_jobs.PM_BASE)
            self.assertFalse(r["ok"])


class FixRule(unittest.TestCase):
    def test_pm_rule_matches_run_log(self):
        rule = next(e for e in fixmemory.BUILTIN if e["id"] == "run-spurs-pm-unlifted")
        self.assertEqual(rule["action"]["type"], "spu_lift_runtime_dumps")
        self.assertTrue(rule["auto"])
        self.assertRegex(PM_LINE, rule["pattern"])
        self.assertNotRegex("[cellSpurs] wid=0 PM resolved (fp=0x6FFFB30E41EE17BC image=1)", rule["pattern"])


class GenericLfqHle(unittest.TestCase):
    def setUp(self):
        self.src = open(os.path.join(GENERIC, "saud_spurs_lfq.inc"), encoding="ascii").read()

    def test_nids_match_names(self):
        for name, want in (("_cellSpursLFQueuePushBody", 0x8A85674D), ("cellSpursLFQueueDetachLv2EventQueue", 0x73E06F91),
                           ("_cellSpursLFQueueInitialize", 0x011EE38B)):
            self.assertEqual(nid(name), want, name)
            self.assertRegex(self.src, r"ps3_hle_register_ctx\(0x%08Xu, \"%s\[saud-generic\]\"" % (want, re.escape(name)))

    def test_manifest_lists_the_file_and_register_call(self):
        import json
        man = json.load(open(os.path.join(GENERIC, "MANIFEST.json"), encoding="utf-8"))
        for f in man["include_order"]:
            self.assertTrue(os.path.isfile(os.path.join(GENERIC, f)))
        for c in man["register_calls"]:
            self.assertIn(f"static void {c}(void)", self.src)

    def test_off_switch(self):
        self.assertIn("SAUD_LFQ_GENERIC_OFF", self.src)


class EnglishOnly(unittest.TestCase):
    def test_no_arabic_in_changed_files(self):
        for p in (os.path.join(ROOT, "saud", "spu_jobs.py"), os.path.join(ROOT, "saud", "fixmemory.py"),
                  os.path.join(ROOT, "saud", "autoconv.py"), os.path.join(GENERIC, "saud_spurs_lfq.inc"),
                  os.path.join(GENERIC, "MANIFEST.json"), os.path.abspath(__file__)):
            self.assertEqual(arabic(open(p, encoding="utf-8").read()), [], p)


if __name__ == "__main__":
    unittest.main()
