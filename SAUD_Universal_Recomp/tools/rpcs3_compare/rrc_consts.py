"""rrc_consts.py -- per-BEGIN/END vertex-program constants from an RPCS3 RSX capture, for chosen textures (t0).
Uses rrc_decode.py's record reader; constants follow the public NV4097 transform-constant registers
(0x1EFC load slot, 0x1F00..0x1F7C data, auto-increment by 4 words per slot).

  python rrc_consts.py CAPTURE.rrc.gz T0HEX[,T0HEX...] [--slots a-b]
"""
import argparse, gzip, struct, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rrc_decode import find_commands, decode, reg_block

ap = argparse.ArgumentParser(); ap.add_argument("capture"); ap.add_argument("t0s"); ap.add_argument("--slots", default="0-467")
a = ap.parse_args()
want = {int(x, 16) for x in a.t0s.split(",")}
lo, hi = (int(x) for x in a.slots.split("-"))
raw = open(a.capture, "rb").read(); d = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
s, e, n = find_commands(d); w = decode(d, s, e); reg = dict(reg_block(d, e) or {})
const = {}; load = 0; be = 0; changed = set()
for m, v in w:
    if m == 0x1EFC:
        load = v
    elif 0x1F00 <= m < 0x1F80:
        i = (m - 0x1F00) // 4; slot = load + i // 4
        const[(slot, i % 4)] = struct.unpack("<f", struct.pack("<I", v))[0]
        if i % 4 == 3 and m == 0x1F7C:
            pass
        changed.add(slot)
    elif m == 0x1808 and v:
        t0 = reg.get(0x1A00, 0)
        if t0 in want:
            sl = sorted(x for x in changed if lo <= x <= hi)
            print(f"be{be:04d} t0={t0:08X} ix=0x{reg.get(0x181C, 0):08X} changed_slots={sl[:40]}")
            for x in sorted({k[0] for k in const if lo <= k[0] <= hi}):
                if x in changed:
                    print(f"   c[{x:3d}] = " + " ".join(f"{const.get((x, c), 0.0):11.4f}" for c in range(4)))
        changed = set()
        be += 1
    elif m == 0x1808:
        pass
    if m == 0x1EFC:
        pass
    reg[m] = v
    # after a draw the load slot register keeps auto-incremented value on hardware; data writes above handle the slot math
