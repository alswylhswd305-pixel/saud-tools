"""[saud-renderonly] tests (2026-12-05, Claude): render-only captures (collision null) get colours per the README.
No temporary folders: nothing is written or deleted."""
import copy, os, unittest
from pathlib import Path
from radar import load, compare

ROOT = Path(__file__).parent


def cap(source, rendered, collision=None):
    return {"scene": "s", "source": source, "coordinate_space": "c", "time_origin": "t", "level_basis": "l",
            "priority_basis": "p", "demo": False, "geometry_complete": False, "audio_complete": False, "duration": 1,
            "geometry": [{"id": "o", "x": 0, "z": 0, "w": 1, "d": 1, "rendered": rendered, "collision": collision}],
            "audio": []}


def status(r, c):
    return compare(r, c)["geometry"][0]["status"]


class RenderOnly(unittest.TestCase):
    def setUp(self):
        os.environ.pop("SAUD_RADAR_STRICT_COLLISION", None)

    def test_missing_render_red(self):
        self.assertEqual(status(cap("reference", True), cap("current", False)), "missing_render")

    def test_render_match_muted_green(self):
        self.assertEqual(status(cap("reference", True), cap("current", True)), "render_match")

    def test_out_of_view_gray(self):
        self.assertEqual(status(cap("reference", False), cap("current", False)), "unknown")
        self.assertEqual(status(cap("reference", False), cap("current", True)), "unknown")

    def test_unknown_render_gray(self):
        self.assertEqual(status(cap("reference", True), cap("current", None)), "unknown")

    def test_collision_rules_unchanged(self):
        self.assertEqual(status(cap("reference", True, True), cap("current", False, True)), "collision_only")
        self.assertEqual(status(cap("reference", True, True), cap("current", True, True)), "verified")
        self.assertEqual(status(cap("reference", True, True), cap("current", True, False)), "no_collision")

    def test_kill_switch_restores_v10(self):
        os.environ["SAUD_RADAR_STRICT_COLLISION"] = "1"
        try:
            self.assertEqual(status(cap("reference", True), cap("current", False)), "unknown")
            self.assertEqual(status(cap("reference", True), cap("current", True)), "unknown")
        finally:
            os.environ.pop("SAUD_RADAR_STRICT_COLLISION", None)

    def test_demo_statuses_unchanged(self):
        r = load(ROOT / "demo/training.reference.json"); c = load(ROOT / "demo/training.current.json")
        os.environ["SAUD_RADAR_STRICT_COLLISION"] = "1"
        try:
            strict = {g["id"]: g["status"] for g in compare(copy.deepcopy(r), copy.deepcopy(c))["geometry"]}
        finally:
            os.environ.pop("SAUD_RADAR_STRICT_COLLISION", None)
        new = {g["id"]: g["status"] for g in compare(r, c)["geometry"]}
        changed = {k: (strict[k], new[k]) for k in new if strict[k] != new[k]}
        # only objects with unknown collision may change, and only from 'unknown'
        for k, (a, b) in changed.items():
            self.assertEqual(a, "unknown", k)


if __name__ == "__main__":
    unittest.main()
