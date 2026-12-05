"""Claude 2026-12-05: the shipped test_doctor.py, rewritten without temporary folders (zero-deletion rule).

Every test that used tempfile.TemporaryDirectory / mkdtemp writes into a new timestamped folder under
saud/test_out/ instead; nothing is deleted. Same assertions as the shipped tests.
Run:  python -I saud/test_doctor_nodelete.py  (from the frame_pacing_doctor_v1_0 folder, or any folder)
"""
import sys, time, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent  # repo layout: doctor.py sits one folder above saud/
sys.path.insert(0, str(PKG))
from doctor import metrics, analyze, compare, run  # noqa: E402

OUT = HERE / "test_out" / time.strftime("%Y%m%d-%H%M%S")


def newdir(name):
    d = OUT / name
    d.mkdir(parents=True, exist_ok=False)
    return d


class Tests(unittest.TestCase):
    def test_even(self):
        self.assertAlmostEqual(metrics([1000 / 60] * 600, 60)["fps"], 60)

    def test_uneven_same_fps(self):
        m = metrics([8, 25.333333] * 300, 60)
        self.assertAlmostEqual(m["fps"], 60)
        self.assertGreater(m["jitter"], 17)

    def test_late(self):
        self.assertEqual(metrics([16, 60], 60)["spikes50"], 1)

    def test_empty(self):
        self.assertIsNone(metrics([0, None], 60))

    def test_demo(self):
        d = newdir("demo")
        r, c = run(PKG / "demo" / "manifest.json", d)
        self.assertEqual(len(r), 4)
        self.assertEqual(c[1]["verdict"], "Promising; repeat A/B/A")
        self.assertEqual(c[0]["verdict"], "Inconclusive")
        self.assertTrue((d / "report.html").exists())

    def test_multifactor(self):
        r, c = run(PKG / "demo" / "manifest.json", newdir("multifactor"))
        r[1]["settings"]["vsync"] = False
        self.assertEqual(compare(r[0], r[1])["verdict"], "Inconclusive")

    def test_no_display(self):
        p = newdir("no_display")
        (p / "a.csv").write_text("MsBetweenPresents,Dropped\n16,0\n17,1\n")
        r = analyze({"name": "x", "presentmon": "a.csv"}, p)
        self.assertIsNone(r["display"])
        self.assertEqual(r["dropped"], 1)

    def test_multiple_chains(self):
        p = newdir("multiple_chains")
        (p / "a.csv").write_text("SwapChainAddress,MsBetweenPresents\n1,16\n2,17\n")
        self.assertRaises(ValueError, analyze, {"name": "x", "presentmon": "a.csv"}, p)

    def test_engine(self):
        p = newdir("engine")
        (p / "a.csv").write_text("MsBetweenPresents\n16\n17\n")
        (p / "e.csv").write_text("simulation_id,spu_critical_wait_ms\n1,3\n1,4\n2,5\n")
        r = analyze({"name": "x", "presentmon": "a.csv", "engine": "e.csv"}, p)
        self.assertEqual(r["engine"]["adjacent_repeats"], 1)
        self.assertEqual(r["engine"]["spu_wait"]["mean"], 4)

    def test_dropped_display(self):
        p = newdir("dropped_display")
        (p / "a.csv").write_text("MsBetweenPresents,MsBetweenDisplayChange,Dropped\n16,16,0\n17,100,1\n")
        r = analyze({"name": "x", "presentmon": "a.csv"}, p)
        self.assertEqual(r["display"]["n"], 1)

    # --- extra checks by Claude (edge cases seen while reading doctor.py) ---
    def test_pm2_na_display_is_excluded(self):
        # PresentMon 2.x writes NA for frames that never reached the screen.
        p = newdir("pm2_na")
        (p / "a.csv").write_text("MsBetweenPresents,MsBetweenDisplayChange\n16,16\n17,NA\n16,17\n")
        r = analyze({"name": "x", "presentmon": "a.csv"}, p)
        self.assertEqual(r["display"]["n"], 2)

    def test_crop_without_time_column_refuses(self):
        # A 2.x CSV with only CPUStartTime cannot be cropped by this version (needs TimeInMs/TimeInSeconds).
        p = newdir("crop_cpustart")
        (p / "a.csv").write_text("CPUStartTime,MsBetweenPresents\n0.0,16\n0.016,17\n")
        self.assertRaises(ValueError, analyze, {"name": "x", "presentmon": "a.csv", "start_s": 0}, p)


if __name__ == "__main__":
    unittest.main(verbosity=2)
