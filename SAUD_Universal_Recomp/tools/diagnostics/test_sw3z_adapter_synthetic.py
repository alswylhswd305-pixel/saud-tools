"""Synthetic test for adapters/sw3z_radar_adapter.py (added by the repo owner's assistant, 2026-12-05).
Builds an INVENTED raw snapshot (no game data): 800 small boxes, 3 of them reported 'in view' by fake job output records,
one huge box that --exclude-larger-than must drop. Checks the capture JSON and the radar's own schema check."""
import json, os, struct, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "adapters"))
import sw3z_radar_adapter as ad            # noqa: E402
from vfcull_raw import FRN, INN, OUTN       # noqa: E402
import radar                                # noqa: E402


def fake_snapshot(view=((0, 0), (1, 5), (7, 99))):
    raw = bytearray(FRN + INN + OUTN)
    # 5 invented planes (4 side planes meeting above the origin + view plane): nx, ny, nz, d
    planes = [(1, 0, 0, -10), (-1, 0, 0, -10), (0, 0, 1, -10), (0, 0, -1, -10), (0, 0, 1, 0)]
    for i, p in enumerate(planes):
        struct.pack_into(">4f", raw, i * 16, *p)
    for j in range(8):
        for k in range(100):
            o = FRN + j * 0x2580 + k * 0x60
            x, z = 100.0 * j + 3.0 * k, 50.0 * k
            big = (j, k) == (4, 50)                                   # one stage-wide bound
            mn = (-100000.0, 0.0, -100000.0) if big else (x, 0.0, z)
            mx = (100000.0, 5.0, 100000.0) if big else (x + 10.0, 5.0, z + 10.0)
            struct.pack_into(">3f", raw, o + 0x30, *mn); struct.pack_into(">3f", raw, o + 0x3C, *mx)
            struct.pack_into(">I", raw, o + 0x28, 0x1000 + j * 0x100 + k)    # invented pointer ("L2")
    for j in range(8):
        p = FRN + INN + j * 0x4B80 + 0x10
        for jj, kk in view:
            if jj == j:
                struct.pack_into(">2I", raw, p, 5, 0x10); struct.pack_into(">I", raw, p + 8, 0x1000 + jj * 0x100 + kk)
                struct.pack_into(">f", raw, p + 12, 1.0); p += 0x10
    return bytes(raw)


class Adapter(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.p = os.path.join(self.t.name, "s_0.bin")
        with open(self.p, "wb") as f:
            f.write(fake_snapshot())

    def tearDown(self):
        self.t.cleanup()

    def test_inventory_and_in_view(self):
        cap = ad.capture(self.p, "reference", "synthetic")
        self.assertEqual(len(cap["geometry"]), 800)
        self.assertEqual(sum(1 for g in cap["geometry"] if g["rendered"]), 3)
        self.assertTrue(all(g["collision"] is None for g in cap["geometry"]))
        radar.validate(cap)
        self.assertEqual(cap["producer"]["raw"], "s_0.bin")           # no absolute path in the output

    def test_exclude_larger_than(self):
        cap = ad.capture(self.p, "current", "synthetic", exclude_larger=50000.0)
        self.assertEqual(len(cap["geometry"]), 799)
        self.assertEqual(len(cap["producer"]["excluded"]), 1)


if __name__ == "__main__":
    unittest.main()
