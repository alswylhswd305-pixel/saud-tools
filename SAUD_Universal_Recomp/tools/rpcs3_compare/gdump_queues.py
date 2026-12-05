"""gdump_queues.py -- SW3Z streaming result buffers in a guest dump: blocks of 0x4B70 bytes (size word at +0x8C, records
from +0x90 as [type, size, ptr, ...]).  Type 5 (size 0x10) = [5, 0x10, L2, float distance]; type 2 (size 0x14) = other.
For each buffer: record counts by type, and the reference point solved from the type-5 (L2 position, distance) pairs.
  python gdump_queues.py DUMP_DIR [DUMP_DIR ...]
"""
import struct, sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gdump_compare import load


def buffers(B):
    lo, E = B["E"]; out = []
    for off in range(0x2B00000, 0x2C00000, 4):
        if struct.unpack_from(">I", E, off)[0] == 0x4B70 and struct.unpack_from(">I", E, off + 8)[0] in (0x10, 0x14) \
                and struct.unpack_from(">I", E, off + 4)[0] in (2, 5):
            out.append(off)
    return out


def records(B, off):
    lo, E = B["E"]; p = off + 4; end = off + 4 + 0x4B70; recs = []
    while p < end:
        t, sz = struct.unpack_from(">2I", E, p)
        if t not in (2, 5) or sz not in (0x10, 0x14):
            break
        ptr = struct.unpack_from(">I", E, p + 8)[0]; val = struct.unpack_from(">f", E, p + 12)[0]
        recs.append((t, ptr, val, p)); p += sz
    return recs


def center(B, recs):
    lo, E = B["E"]; P = []; D = []
    for t, ptr, val, p in recs:
        if t == 5 and 0x2300000 <= ptr - lo < 0x2320000:
            P.append(struct.unpack_from(">3f", E, ptr - lo + 4)); D.append(val)
    if len(P) < 5:
        return None, len(P)
    P = np.array(P); D = np.array(D)
    A = 2 * (P[1:] - P[0]); b = (P[1:] ** 2).sum(1) - (P[0] ** 2).sum() - (D[1:] ** 2 - D[0] ** 2)
    c = np.linalg.lstsq(A, b, rcond=None)[0]
    err = np.abs(np.sqrt(((P - c) ** 2).sum(1)) - D)
    return (np.round(c).astype(int).tolist(), round(float(np.median(err)), 1), round(float(err.max()), 1)), len(P)


for d in sys.argv[1:]:
    B = load(d); print(d)
    for off in buffers(B):
        r = records(B, off); n5 = sum(1 for x in r if x[0] == 5); n2 = len(r) - n5
        c, n = center(B, r)
        print(f"  buffer E+{off - 0x8C:X}: records {len(r)} (type5 {n5}, type2 {n2}); type-5 center/median err/max err: {c}")
