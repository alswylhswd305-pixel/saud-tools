"""placement_table.py -- list the SW3Z map-placement records found in a memscan.py dump (scan_dump.bin), and compare the
records of two dumps (ours vs RPCS3) word by word.

Record layout as observed (big-endian): ... w0=0, w1=model id, w2=1, w3=0, x, y, z (floats), 1.0, ...; records 0xE0 apart.
A record is taken to start at the header (w0); the 0xE0 bytes from there are compared.

  python placement_table.py DUMP.bin [--mark "x,z;x,z"]                 list records
  python placement_table.py OURS.bin RPCS3.bin [--mark "x,z;x,z"]       compare (matched by id + position)
"""
import argparse, struct

REC = 0xE0


def records(b):
    out = {}
    for o in range(0, len(b) - REC, 4):
        w0, w1, w2, w3 = struct.unpack_from(">4I", b, o)
        if w0 == 0 and w2 == 1 and w3 == 0 and 0 < w1 < 0x10000:
            x, y, z, s = struct.unpack_from(">4f", b, o + 16)
            if s == 1.0 and all(abs(v) < 2e5 for v in (x, y, z)) and (x or z):
                out[o] = {"off": o, "id": w1, "pos": (round(x), round(y), round(z)), "raw": b[o:o + REC]}
    return out


def words(raw):
    return [struct.unpack_from(">I", raw, i)[0] for i in range(0, len(raw), 4)]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("a"); ap.add_argument("b", nargs="?"); ap.add_argument("--mark", default="")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    marks = {tuple(int(float(v)) for v in m.split(",")) for m in a.mark.split(";") if m}
    A = records(open(a.a, "rb").read())
    if not a.b:
        first = min(A) if A else 0
        for o, r in sorted(A.items()):
            mk = "MISSING" if (r["pos"][0], r["pos"][2]) in marks else ""
            w = words(r["raw"])
            print(f"+0x{o:06X} idx={(o - first) // REC if (o - first) % REC == 0 else '?':>4} id=0x{r['id']:03X} pos={r['pos']} {mk:7s} "
                  f"w7..15={' '.join(f'{x:08X}' for x in w[7:16])}")
        print(f"{len(A)} records")
        return
    B = records(open(a.b, "rb").read())
    kb = {(r["id"], r["pos"]): r for r in B.values()}
    same = diff = only = 0
    for o, r in sorted(A.items()):
        k = (r["id"], r["pos"]); mk = "MISSING" if (r["pos"][0], r["pos"][2]) in marks else ""
        if k not in kb:
            only += 1; print(f"only in first: +0x{o:06X} id=0x{r['id']:03X} pos={r['pos']} {mk}"); continue
        wa, wb = words(r["raw"]), words(kb[k]["raw"])
        d = [(i, wa[i], wb[i]) for i in range(len(wa)) if wa[i] != wb[i]]
        if d:
            diff += 1
        else:
            same += 1
        if d or mk or a.all:
            print(f"+0x{o:06X} id=0x{r['id']:03X} pos={r['pos']} {mk:7s} differing words: "
                  + (" ".join(f"[{i * 4:#04x}] {x:08X}/{y:08X}" for i, x, y in d[:10]) if d else "none"))
    print(f"records: first {len(A)}, second {len(B)}; matched identical {same}, matched differing {diff}, only in first {only}")


if __name__ == "__main__":
    main()
