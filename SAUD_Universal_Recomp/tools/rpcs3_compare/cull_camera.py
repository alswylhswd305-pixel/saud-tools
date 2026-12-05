"""cull_camera.py -- SW3Z cull-job frustum (shared 0x130-byte block at heap E+0x2B7EC00, read by every
StageObjVFCull job): 5 planes (nx, ny, nz, d) at +0x00..+0x4C.  Prints the apex of the 4 side planes (= camera
position) and the 5th plane's normal (= view direction) for each dump.
  python cull_camera.py DUMP_DIR [...]
"""
import struct, sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gdump_compare import load
for d in sys.argv[1:]:
    B = load(d); lo, E = B["E"]
    P = np.array(struct.unpack_from(">20f", E, 0x2B7EC00)).reshape(5, 4)
    A = P[:4, :3]; b = -P[:4, 3]
    c, res, *_ = np.linalg.lstsq(A, b, rcond=None)
    n = P[4, :3]; yaw = np.degrees(np.arctan2(n[0], n[2]))
    print(f"{d}: camera apex {np.round(c).astype(int).tolist()} (plane residual {np.round(A @ c - b, 1).tolist()}), "
          f"view dir {np.round(n, 3).tolist()} yaw {yaw:.1f} deg")
