"""sf_savegen.py -- SAUD sandbox save generator (writes NEW folders only; the operator's save is only read).

  python sf_savegen.py --out NAME [--base DIR] [--slot 0] OFF=HEX [OFF=HEX ...]   e.g. 0x8F4=0000 0x8FA=0001
  python sf_savegen.py --out NAME --fill 0x8F4:0x8FE:00                            fill a range with one byte

Copies the base savedata folder (default: the replay recording's start snapshot save_backups/auto_20261129-023449/
savedata) to sfauto/save_gen/NAME/savedata and patches APP.BIN of save slot --slot (slot size 0x18000; offsets are
inside the slot). The port writes and reads APP.BIN as plain bytes with no checksum (verified: two saves differ only
at 0x2B/0x30), so a patched file loads as is. Prints the bytes changed. Never touches state_ringwatch or save_backups.
"""
import argparse, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__)); SF = os.path.abspath(os.path.join(HERE, ".."))
BASE = os.path.join(SF, "save_backups", "auto_20261129-023449", "savedata"); SLOT = 0x18000

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--base", default=BASE)
    ap.add_argument("--slot", type=int, default=0); ap.add_argument("--fill", action="append", default=[]); ap.add_argument("patch", nargs="*")
    a = ap.parse_args()
    dst = os.path.join(SF, "save_gen", a.out, "savedata")
    if os.path.exists(dst): sys.exit(f"{dst} exists; pick a new --out (nothing is overwritten)")
    shutil.copytree(a.base, dst)
    p = os.path.join(dst, "BLUS30471-SAVEDATA", "APP.BIN"); b = bytearray(open(p, "rb").read()); base = a.slot * SLOT; n = 0
    for f in a.fill:
        lo, hi, v = f.split(":"); lo, hi, v = int(lo, 0), int(hi, 0), int(v, 16)
        for o in range(lo, hi):
            if b[base + o] != v: n += 1
            b[base + o] = v
    for pt in a.patch:
        off, hx = pt.split("="); off = int(off, 0); data = bytes.fromhex(hx)
        old = bytes(b[base + off:base + off + len(data)]); b[base + off:base + off + len(data)] = data
        print(f"  slot{a.slot}+0x{off:X}: {old.hex()} -> {data.hex()}"); n += sum(x != y for x, y in zip(old, data))
    open(p, "wb").write(b); print(f"{dst}: {n} bytes changed")
    open(os.path.join(SF, "save_gen", a.out, "PATCH.txt"), "w").write(" ".join(sys.argv[1:]) + "\n")

if __name__ == "__main__":
    main()
