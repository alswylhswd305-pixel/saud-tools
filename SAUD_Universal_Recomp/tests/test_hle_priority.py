"""Fixed HLE priority (saud.autoconv Engine._hle_priority, 2026-12-04): pack > generic, first registration wins, same-rank
duplicates need a declared winner. Synthetic HLE files only."""
import os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from saud import autoconv as ac     # noqa: E402


def inc(fn, regs):
    body = "".join(f'    ps3_hle_register_ctx(0x{nid:08X}u, "{name}", {handler});\n' for nid, name, handler in regs)
    return f"static void {fn}(void)\n{{\n{body}}}\n"


class HlePriority(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); d = self.t.name
        self.pd, self.gd, self.out = os.path.join(d, "pack"), os.path.join(d, "generic"), os.path.join(d, "proj")
        for x in (self.pd, self.gd, self.out):
            os.makedirs(x)
        open(os.path.join(self.pd, "a.inc"), "w").write(inc("reg_a", [(0x11, "f[a]", "ha"), (0x22, "g[a]", "ha2")]))
        open(os.path.join(self.pd, "b.inc"), "w").write(inc("reg_b", [(0x22, "g[b]", "hb")]))
        open(os.path.join(self.gd, "g.inc"), "w").write(inc("reg_g", [(0x11, "f[gen]", "hg")]))
        self.man = {"include_order": ["a.inc", "b.inc"], "register_calls": ["reg_a", "reg_b"], "winners": {"0x00000022": "a.inc"}}
        self.gman = {"include_order": ["g.inc"], "register_calls": ["reg_g"]}

    def tearDown(self):
        self.t.cleanup()

    def run_check(self, man=None, generic_first=False):
        man = man or self.man
        return ac.Engine._hle_priority(self.out, man, self.pd, man["include_order"], man["register_calls"], self.gman, self.gd,
                                       generic_first)

    def test_pack_beats_generic(self):
        r = self.run_check()
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["multi"][0x11]["winner"], "a.inc")
        self.assertIn("WINNER pack:a.inc", open(os.path.join(self.out, "hle_priority.txt")).read())

    def test_old_order_switch(self):
        self.assertEqual(self.run_check(generic_first=True)["multi"][0x11]["winner"], "g.inc")

    def test_same_rank_needs_declared_winner(self):
        man = dict(self.man, winners={})
        r = self.run_check(man)
        self.assertTrue(any("0x00000022" in e and "no declared winner" in e for e in r["errors"]), r["errors"])

    def test_declared_winner_must_register_first(self):
        man = dict(self.man, winners={"0x00000022": "b.inc"})
        r = self.run_check(man)
        self.assertTrue(any("declared winner b.inc but a.inc registers first" in e for e in r["errors"]), r["errors"])


if __name__ == "__main__":
    unittest.main()
